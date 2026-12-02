// Shortest RELATED_TO path from any skill the candidate has to the target skill.
// Ties are broken by hop count, then by the path's skill names, so the answer is
// deterministic. The hop limit (4) must match MAX_HOPS in skills_graph.scoring.
//
// $candidate_id, $target
MATCH (:Candidate {id: $candidate_id})-[:HAS]->(known:Skill)
MATCH (target:Skill {name: $target})
WHERE known <> target
MATCH p = allShortestPaths((known)-[:RELATED_TO*..4]-(target))
WITH [n IN nodes(p) | n.name] AS names
RETURN names AS path, size(names) - 1 AS hops
ORDER BY hops ASC, reduce(acc = '', n IN names | acc + '>' + n) ASC
LIMIT 1
