MATCH (s:Skill)
OPTIONAL MATCH (s)-[:PART_OF]->(f:SkillFamily)
RETURN s.name AS name,
       f.name AS family,
       coalesce(s.aliases, []) AS aliases,
       coalesce(s.case_sensitive, []) AS case_sensitive
ORDER BY name
