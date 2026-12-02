MATCH (c:Candidate {id: $id})
RETURN c.id AS id, c.name AS name
