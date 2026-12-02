// Drop REQUIRES edges that a re-loaded job no longer lists.
// $rows: [{id, requires: [{skill, level, must_have}]}]
UNWIND $rows AS row
MATCH (:Job {id: row.id})-[old:REQUIRES]->(s:Skill)
WHERE NOT s.name IN [q IN row.requires | q.skill]
DELETE old
