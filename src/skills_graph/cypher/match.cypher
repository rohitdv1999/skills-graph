// Per-requirement match of one candidate against one job.
//
// Parameters
//   $job_id, $candidate_id
//   $as_of        ISO date the recency decay is measured at
//   $half_life    years for recency to halve
//   $floor        lowest recency a skill can decay to
//   $partial_cap  most a related (non-direct) skill can earn
//
// One output row per REQUIRES edge of the job:
//   matched  the candidate HAS the skill          credit = recency
//   partial  not held, but a held skill is        credit = cap * edge weight * recency
//            RELATED_TO it (best neighbour wins;  of the neighbour
//            ties go to the lower skill name)
//   missing  neither                              credit = 0

MATCH (:Job {id: $job_id})-[req:REQUIRES]->(s:Skill)

// 1. Direct evidence.
OPTIONAL MATCH (:Candidate {id: $candidate_id})-[h:HAS]->(s)
WITH req, s, h,
     CASE WHEN h IS NULL THEN null
          ELSE toFloat(duration.inDays(h.last_used, date($as_of)).days) END AS days
WITH req, s, h,
     0.5 ^ (CASE WHEN days < 0 THEN 0.0 ELSE days END / 365.25 / $half_life) AS raw
WITH req, s, h, CASE WHEN raw < $floor THEN $floor ELSE raw END AS recency

// 2. Related evidence, only when there is no direct evidence.
OPTIONAL MATCH (:Candidate {id: $candidate_id})-[hn:HAS]->(n:Skill)-[rel:RELATED_TO]-(s)
WHERE h IS NULL
WITH req, s, h, recency, n, rel,
     CASE WHEN n IS NULL THEN null
          ELSE toFloat(duration.inDays(hn.last_used, date($as_of)).days) END AS n_days
WITH req, s, h, recency, n, rel,
     0.5 ^ (CASE WHEN n_days < 0 THEN 0.0 ELSE n_days END / 365.25 / $half_life) AS n_raw
WITH req, s, h, recency, n,
     CASE WHEN n IS NULL THEN null
          ELSE $partial_cap * rel.weight
               * (CASE WHEN n_raw < $floor THEN $floor ELSE n_raw END) END AS partial_credit
ORDER BY partial_credit DESC, n.name ASC
WITH req, s, h, recency,
     collect({via: n.name, credit: partial_credit})[0] AS best

RETURN s.name AS skill,
       req.level AS level,
       req.must_have AS must_have,
       CASE WHEN h IS NOT NULL THEN 'matched'
            WHEN best.via IS NOT NULL THEN 'partial'
            ELSE 'missing' END AS status,
       CASE WHEN h IS NOT NULL THEN recency
            WHEN best.via IS NOT NULL THEN best.credit
            ELSE 0.0 END AS credit,
       CASE WHEN h IS NULL THEN best.via END AS via,
       h.years AS years,
       recency
