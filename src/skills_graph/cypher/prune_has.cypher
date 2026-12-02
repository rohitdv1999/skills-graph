// $rows: [{id, skills: [{skill, years, last_used}]}]
UNWIND $rows AS row
MATCH (:Candidate {id: row.id})-[old:HAS]->(s:Skill)
WHERE NOT s.name IN [h IN row.skills | h.skill]
DELETE old
