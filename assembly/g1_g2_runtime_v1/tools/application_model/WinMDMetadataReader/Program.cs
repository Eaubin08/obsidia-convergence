using System.Reflection;
using System.Reflection.Metadata;
using System.Reflection.Metadata.Ecma335;
using System.Reflection.PortableExecutable;
using System.Text.Json;

sealed class SigTypeProvider : ISignatureTypeProvider<string, object?>
{
    readonly MetadataReader reader;
    public SigTypeProvider(MetadataReader reader) => this.reader = reader;
    public string GetArrayType(string elementType, ArrayShape shape) => $"{elementType}[rank={shape.Rank}]";
    public string GetByReferenceType(string elementType) => $"ref {elementType}";
    public string GetFunctionPointerType(MethodSignature<string> signature) => $"fnptr({string.Join(',', signature.ParameterTypes)})->{signature.ReturnType}";
    public string GetGenericInstantiation(string genericType, System.Collections.Immutable.ImmutableArray<string> typeArguments) => $"{genericType}<{string.Join(',', typeArguments)}>";
    public string GetGenericMethodParameter(object? genericContext, int index) => $"!!{index}";
    public string GetGenericTypeParameter(object? genericContext, int index) => $"!{index}";
    public string GetModifiedType(string modifier, string unmodifiedType, bool isRequired) => $"{(isRequired ? "modreq" : "modopt")}({modifier}) {unmodifiedType}";
    public string GetPinnedType(string elementType) => $"pinned {elementType}";
    public string GetPointerType(string elementType) => $"{elementType}*";
    public string GetPrimitiveType(PrimitiveTypeCode typeCode) => typeCode.ToString();
    public string GetSZArrayType(string elementType) => $"{elementType}[]";
    public string GetTypeFromDefinition(MetadataReader r, TypeDefinitionHandle handle, byte rawTypeKind) => FullName(r, r.GetTypeDefinition(handle));
    public string GetTypeFromReference(MetadataReader r, TypeReferenceHandle handle, byte rawTypeKind) => FullName(r, r.GetTypeReference(handle));
    public string GetTypeFromSpecification(MetadataReader r, object? context, TypeSpecificationHandle handle, byte rawTypeKind) => r.GetTypeSpecification(handle).DecodeSignature(this, context);
    static string FullName(MetadataReader r, TypeDefinition t) => Join(r.GetString(t.Namespace), r.GetString(t.Name));
    static string FullName(MetadataReader r, TypeReference t) => Join(r.GetString(t.Namespace), r.GetString(t.Name));
    static string Join(string ns, string n) => string.IsNullOrEmpty(ns) ? n : ns + "." + n;
    public static string DescribeType(MetadataReader r, EntityHandle handle, SigTypeProvider provider) => handle.Kind switch
    {
        HandleKind.TypeDefinition => FullName(r, r.GetTypeDefinition((TypeDefinitionHandle)handle)),
        HandleKind.TypeReference => FullName(r, r.GetTypeReference((TypeReferenceHandle)handle)),
        HandleKind.TypeSpecification => r.GetTypeSpecification((TypeSpecificationHandle)handle).DecodeSignature(provider, null),
        _ => handle.Kind.ToString()
    };
}

static class Program
{
    static int Main(string[] args)
    {
        try
        {
            if (args.Length != 1) throw new ArgumentException("One WinMD path required");
            var path = Path.GetFullPath(args[0]);
            var allowedRoot = Path.GetFullPath(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "System32", "WinMetadata")) + Path.DirectorySeparatorChar;
            if (!path.StartsWith(allowedRoot, StringComparison.OrdinalIgnoreCase) || !path.EndsWith(".winmd", StringComparison.OrdinalIgnoreCase))
                throw new UnauthorizedAccessException("Only Windows System32 WinMetadata .winmd files are accepted");
            using var stream = File.OpenRead(path);
            using var pe = new PEReader(stream, PEStreamOptions.LeaveOpen);
            if (!pe.HasMetadata) throw new BadImageFormatException("WinMD has no ECMA metadata");
            var reader = pe.GetMetadataReader(MetadataReaderOptions.ApplyWindowsRuntimeProjections);
            var provider = new SigTypeProvider(reader);
            var userTypeCount = reader.TypeDefinitions.Count(h => reader.GetString(reader.GetTypeDefinition(h).Name) != "<Module>");
            var types = new List<object>();
            foreach (var handle in reader.TypeDefinitions)
            {
                var type = reader.GetTypeDefinition(handle);
                var name = reader.GetString(type.Name);
                if (name == "<Module>") continue;
                var ns = reader.GetString(type.Namespace);
                var methods = new List<object>();
                foreach (var methodHandle in type.GetMethods().Take(128))
                {
                    var method = reader.GetMethodDefinition(methodHandle);
                    var signature = method.DecodeSignature(provider, null);
                    methods.Add(new {
                        name = reader.GetString(method.Name),
                        token = MetadataTokens.GetToken(methodHandle),
                        returnType = signature.ReturnType,
                        parameters = signature.ParameterTypes,
                        genericParameterCount = signature.GenericParameterCount,
                        attributes = method.Attributes.ToString()
                    });
                }
                var properties = type.GetProperties().Take(128).Select(propertyHandle => {
                    var property = reader.GetPropertyDefinition(propertyHandle);
                    var sig = property.DecodeSignature(provider, null);
                    var accessors = property.GetAccessors();
                    return new {
                        name = reader.GetString(property.Name),
                        token = MetadataTokens.GetToken(propertyHandle),
                        type = sig.ReturnType,
                        indexParameters = sig.ParameterTypes,
                        getter = accessors.Getter.IsNil ? null : reader.GetString(reader.GetMethodDefinition(accessors.Getter).Name),
                        setter = accessors.Setter.IsNil ? null : reader.GetString(reader.GetMethodDefinition(accessors.Setter).Name)
                    };
                }).ToArray();
                var events = type.GetEvents().Take(128).Select(eventHandle => {
                    var ev = reader.GetEventDefinition(eventHandle);
                    return new {
                        name = reader.GetString(ev.Name),
                        token = MetadataTokens.GetToken(eventHandle),
                        eventType = SigTypeProvider.DescribeType(reader, ev.Type, provider)
                    };
                }).ToArray();
                var interfaces = type.GetInterfaceImplementations().Select(h => {
                    var impl = reader.GetInterfaceImplementation(h);
                    return SigTypeProvider.DescribeType(reader, impl.Interface, provider);
                }).ToArray();
                types.Add(new { @namespace = ns, name, token = MetadataTokens.GetToken(handle), attributes = type.Attributes.ToString(),
                    methods, properties, events, interfaces, methodsTruncated = type.GetMethods().Count > 128,
                    propertiesTruncated = type.GetProperties().Count > 128, eventsTruncated = type.GetEvents().Count > 128 });
                if (types.Count >= 512) break;
            }
            Console.WriteLine(JsonSerializer.Serialize(new {
                schema = "P1_WINRT_WINMD_METADATA_CANDIDATE_V1", path, assembly = reader.GetString(reader.GetAssemblyDefinition().Name),
                types, typeCountTotal = userTypeCount, typeCountReturned = types.Count, typeEnumerationTruncated = userTypeCount > types.Count,
                metadataReader = "System.Reflection.Metadata / PEReader", classInstantiated = false, methodInvoked = false,
                epistemicStatus = "LOCAL_WINMD_METADATA_DECLARATION"
            }));
            return 0;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(JsonSerializer.Serialize(new { error = ex.GetType().Name, detail = ex.Message }));
            return 2;
        }
    }
}
