// Constraints and indexes. Every statement is IF NOT EXISTS, so running this on
// every startup is safe. Statements are separated by semicolons.

CREATE CONSTRAINT skill_name IF NOT EXISTS FOR (s:Skill) REQUIRE s.name IS UNIQUE;
CREATE CONSTRAINT family_name IF NOT EXISTS FOR (f:SkillFamily) REQUIRE f.name IS UNIQUE;
CREATE CONSTRAINT job_id IF NOT EXISTS FOR (j:Job) REQUIRE j.id IS UNIQUE;
CREATE CONSTRAINT candidate_id IF NOT EXISTS FOR (c:Candidate) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT resource_id IF NOT EXISTS FOR (r:Resource) REQUIRE r.id IS UNIQUE;
CREATE INDEX job_company IF NOT EXISTS FOR (j:Job) ON (j.company);
CREATE INDEX resource_kind IF NOT EXISTS FOR (r:Resource) ON (r.kind)
