// One RELATED_TO edge per pair, stored a -> b with a < b and read undirected.
// $rows: [{a, b, weight}]
UNWIND $rows AS row
MATCH (a:Skill {name: row.a}), (b:Skill {name: row.b})
MERGE (a)-[r:RELATED_TO]->(b)
SET r.weight = row.weight
