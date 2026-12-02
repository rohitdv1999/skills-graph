// Resources that teach a skill: shortest first, then by title.
MATCH (r:Resource)-[:TEACHES]->(:Skill {name: $skill})
RETURN r.id AS id, r.title AS title, r.kind AS kind, r.hours AS hours
ORDER BY r.hours ASC, r.title ASC
