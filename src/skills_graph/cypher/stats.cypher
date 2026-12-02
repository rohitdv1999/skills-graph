// Node and relationship counts, one single-row subquery per figure.
CALL { MATCH (:Skill) RETURN count(*) AS skills }
CALL { MATCH (:SkillFamily) RETURN count(*) AS families }
CALL { MATCH (:Job) RETURN count(*) AS jobs }
CALL { MATCH (:Candidate) RETURN count(*) AS candidates }
CALL { MATCH (:Resource) RETURN count(*) AS resources }
CALL { MATCH ()-[:RELATED_TO]->() RETURN count(*) AS related_to }
CALL { MATCH ()-[:PART_OF]->() RETURN count(*) AS part_of }
CALL { MATCH ()-[:REQUIRES]->() RETURN count(*) AS requires }
CALL { MATCH ()-[:HAS]->() RETURN count(*) AS has }
CALL { MATCH ()-[:TEACHES]->() RETURN count(*) AS teaches }
RETURN skills, families, jobs, candidates, resources, related_to, part_of, requires, has, teaches
