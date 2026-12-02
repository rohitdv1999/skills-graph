// last_used is stored as a Cypher DATE so match.cypher can do date arithmetic.
// $rows: [{id, skills: [{skill, years, last_used}]}]
UNWIND $rows AS row
MATCH (c:Candidate {id: row.id})
UNWIND row.skills AS h
MATCH (s:Skill {name: h.skill})
MERGE (c)-[r:HAS]->(s)
SET r.years = h.years,
    r.last_used = date(h.last_used)
