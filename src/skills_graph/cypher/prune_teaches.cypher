// $rows: [{id, teaches: [skill name]}]
UNWIND $rows AS row
MATCH (:Resource {id: row.id})-[old:TEACHES]->(s:Skill)
WHERE NOT s.name IN row.teaches
DELETE old
