// $rows: [{id, name, headline}]
UNWIND $rows AS row
MERGE (c:Candidate {id: row.id})
SET c.name = row.name,
    c.headline = row.headline
