// $rows: [{id, title, company, description}]
UNWIND $rows AS row
MERGE (j:Job {id: row.id})
SET j.title = row.title,
    j.company = row.company,
    j.description = row.description
