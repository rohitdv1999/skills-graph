// $rows: [{id, requires: [{skill, level, must_have}]}]
UNWIND $rows AS row
MATCH (j:Job {id: row.id})
UNWIND row.requires AS q
MATCH (s:Skill {name: q.skill})
MERGE (j)-[r:REQUIRES]->(s)
SET r.level = q.level,
    r.must_have = q.must_have
