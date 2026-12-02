// $rows: [{id, title, kind, hours}]
UNWIND $rows AS row
MERGE (r:Resource {id: row.id})
SET r.title = row.title,
    r.kind = row.kind,
    r.hours = row.hours
