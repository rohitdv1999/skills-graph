// $rows: [{id, teaches: [skill name]}]
UNWIND $rows AS row
MATCH (r:Resource {id: row.id})
UNWIND row.teaches AS skill_name
MATCH (s:Skill {name: skill_name})
MERGE (r)-[:TEACHES]->(s)
