// Jobs that share required skills with $job_id, ranked by Jaccard similarity of
// their required-skill sets. $job_id, $limit
MATCH (j:Job {id: $job_id})-[:REQUIRES]->(s:Skill)<-[:REQUIRES]-(o:Job)
WHERE o <> j
WITH j, o, collect(s.name) AS shared
MATCH (j)-[:REQUIRES]->(a:Skill)
WITH j, o, shared, count(a) AS n_this
MATCH (o)-[:REQUIRES]->(b:Skill)
WITH o, shared, n_this, count(b) AS n_other
RETURN o.id AS id,
       o.title AS title,
       o.company AS company,
       shared,
       toFloat(size(shared)) / (n_this + n_other - size(shared)) AS similarity
ORDER BY similarity DESC, id ASC
LIMIT $limit
