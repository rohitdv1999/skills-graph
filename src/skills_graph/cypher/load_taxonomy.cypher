// Skills and their families. $rows: [{name, family, aliases, case_sensitive}]
UNWIND $rows AS row
MERGE (f:SkillFamily {name: row.family})
MERGE (s:Skill {name: row.name})
SET s.aliases = row.aliases,
    s.case_sensitive = row.case_sensitive
MERGE (s)-[:PART_OF]->(f)
