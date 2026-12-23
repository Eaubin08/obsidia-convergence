"""P6-C: expose ALL exact persisted senses without changing the pinned corpus.

This is a readonly recovery of exposure, not recovery of absent original archives.
No lexical relation is inferred beyond a stored list or synset membership.
"""
import hashlib
import json
import sqlite3
from pathlib import Path

from brody.linguistic.lexical_corpus import DB_PATH
from brody.linguistic.communication import digest


def _sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8*1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def recover_stored_lexicon(lemmas, *, language='fr'):
    """Exact, case-sensitive stored-lemma lookup; no LIMIT 20 or sense selection.

    Source SHA/version/license describe the pinned registry, not authenticated
    original source contents. Definitions remain exactly as persisted (possibly
    already truncated); original identifiers are never reconstructed from prose.
    """
    if (language not in ('fr', 'en') or not isinstance(lemmas, (list, tuple))
        or len(lemmas) > 256 or any(not isinstance(x, str) or not x or x != x.strip() for x in lemmas)):
        raise ValueError('P6_INVALID_LEXICAL_RECOVERY_REQUEST')
    requested = sorted(set(lemmas))
    db_path = Path(DB_PATH).resolve()
    base = db_path.parent
    pin = json.loads((base/'PRE_REASONING_CORPUS_PIN_V1.json').read_text(encoding='utf-8'))
    db_sha = _sha(db_path)
    if db_sha != pin['database_sha256']:
        raise ValueError('P6_RECOVERY_CORPUS_HASH_MISMATCH')
    for filename, key in [('MANIFEST.json', 'manifest_sha256'),
                          ('INGESTION_REPORT.json', 'ingestion_report_sha256')]:
        if _sha(base/filename) != pin[key]:
            raise ValueError('P6_RECOVERY_METADATA_MISMATCH')
    declared = json.loads((base/'DOWNLOAD_MANIFEST.json').read_text(encoding='utf-8'))
    expected = {s['id']: s for s in declared}
    conn = sqlite3.connect(db_path.as_uri()+'?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute('PRAGMA query_only=ON')
        sources = {s['id']: dict(s) for s in conn.execute('SELECT * FROM sources ORDER BY id')}
        for sid, source in sources.items():
            if (sid not in expected or source['checksum'] != expected[sid]['sha256']
                or source['license'] != expected[sid]['license'] or not source['version']):
                raise ValueError('P6_RECOVERY_SOURCE_REGISTRY_MISMATCH')
        records = []
        if requested:
            placeholders = ','.join('?' for _ in requested)
            rows = conn.execute('SELECT * FROM senses WHERE lang=? AND lemma IN ('
                                +placeholders+') ORDER BY id', [language]+requested)
            for row in rows:
                record = dict(row)
                if record['source_id'] not in sources:
                    raise ValueError('P6_RECOVERY_UNKNOWN_SOURCE')
                record['source'] = sources[record['source_id']].copy()
                # Raw JSON strings stay in synonyms/antonyms; parsed lists are additive.
                for field in ('synonyms', 'antonyms'):
                    values = json.loads(record[field]) if record[field] else []
                    if not isinstance(values, list) or any(not isinstance(v, str) for v in values):
                        raise ValueError('P6_RECOVERY_INVALID_STORED_RELATION')
                    record[field+'_members'] = values
                record['definition_scope'] = 'STORED_TEXT_NOT_RECOVERED_ORIGINAL'
                records.append(record)
    finally:
        conn.close()
    relations = []
    for record in records:
        source = record['source']
        namespace = dict(source_id=source['id'], version=source['version'],
                         source_sha256=source['checksum'], language=record['lang'])
        for field in ('synonyms', 'antonyms'):
            for index, member in enumerate(record[field+'_members']):
                if field == 'synonyms' and source['id'] == 'oewn_2025':
                    kind = 'SYNSET_MEMBERSHIP'
                    origin = dict(kind='SYNSET', id=record['sense_id'], **namespace)
                elif field == 'synonyms' and source['id'] == 'thes_fr':
                    kind = 'SYNONYM_LIST_MEMBER'
                    origin = dict(kind='STORED_HEAD_SENSE', id=record['sense_id'],
                                  lemma=record['lemma'], **namespace)
                elif field == 'antonyms':
                    kind = 'STORED_ANTONYM'
                    origin = dict(kind='STORED_HEAD_SENSE', id=record['sense_id'],
                                  lemma=record['lemma'], **namespace)
                else:
                    continue
                relations.append(dict(kind=kind, source=origin,
                    target=dict(kind='LEXEME', lemma=member, language=record['lang']),
                    direction='SOURCE_NODE_TO_STORED_LIST_MEMBER',
                    status='ATTESTED_LEXICAL_RELATION',
                    attestation_scope='PINNED_CORPUS_STORED_LIST',
                    stored_row_id=record['id'], stored_list=field, member_index=index,
                    record_sha256=digest(record), source_license=source['license']))
    result = dict(schema='BRODY_P6_STORED_LEXICAL_RECOVERY_V1',
        request=dict(lemmas=requested, language=language), records=records, relations=relations,
        completeness='ALL_EXACT_MATCHING_PERSISTED_ROWS_NOT_ALL_ORIGINAL_SENSES',
        provenance=dict(database_sha256=db_sha, source_registry_sha256=digest(sources),
                        persistence='NONE', original_archives_authenticated=False),
        uncertainties=['ORIGINAL_ARCHIVE_CONTENTS_SOURCE_UNVERIFIED',
            'NO_ANTONYM_HYPERNYM_HYPONYM_MERONYM_HOLONYM_RECONSTRUCTION',
            'STORED_XMLITTRE_IDS_ARE_INGESTION_COUNTERS_NOT_ORIGINAL_XML_IDS'],
        phonetic_resource_status='P6_A_PHONETIC_RESOURCE_MISSING',
        decision_authority='KX108_ONLY', allowed_to_decide=False, readonly=True)
    result['sha256'] = digest(result)
    return result
