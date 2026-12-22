export function BrandLogo({ src, name, size = 38 }: { src?: string; name: string; size?: number }) {
  const file = (src || "").split("/").pop() || "custom.svg";
  const safe = /^[a-z0-9._-]+$/i.test(file) ? file : "custom.svg";
  return <img className="app-logo" width={size} height={size} src={`/product-assets/logos/${safe}`} alt={`${name} logo`} loading="lazy" onError={(event) => { event.currentTarget.src = "/product-assets/logos/custom.svg"; }} />;
}
