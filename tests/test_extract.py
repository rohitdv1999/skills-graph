import pytest

from skills_graph.extract import Extractor
from skills_graph.models import SkillRecord
from skills_graph.seed import load_seed


@pytest.fixture(scope="module")
def extractor():
    return Extractor([SkillRecord(**s.model_dump()) for s in load_seed().skills])


def found(extractor, text):
    return [s.skill for s in extractor.extract(text).skills]


def negated(extractor, text):
    return [s.skill for s in extractor.extract(text).negated]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Experience with k8s and Postgres", ["Kubernetes", "PostgreSQL"]),
        ("kube, GOLANG and CSharp", ["Kubernetes", "Go", "C#"]),
        ("We use TypeScript, Node.js and Next.js.", ["TypeScript", "Node.js", "Next.js"]),
        (
            "PySpark and Kafka pipelines on AWS",
            ["Apache Spark", "Apache Kafka", "Amazon Web Services"],
        ),
        ("CI/CD with GitHub Actions", ["CI/CD", "GitHub Actions"]),
        (
            "fine tuning and retrieval augmented generation",
            ["Fine-Tuning", "Retrieval-Augmented Generation"],
        ),
        ("Google Cloud and Pub/Sub", ["Google Cloud Platform", "Google Pub/Sub"]),
        (
            "LLMs, NLP and a/b testing",
            ["Large Language Models", "Natural Language Processing", "A/B Testing"],
        ),
    ],
)
def test_alias_normalization(extractor, text, expected):
    assert found(extractor, text) == expected


def test_normalisation_keeps_the_surface_form(extractor):
    (skill,) = extractor.extract("Strong Postgres skills").skills
    assert (skill.skill, skill.mentions) == ("PostgreSQL", ["Postgres"])


def test_word_boundaries_prevent_false_hits(extractor):
    # JavaScript is not Java, Node.js is not JS, PostgreSQL is not SQL
    assert found(extractor, "JavaScript") == ["JavaScript"]
    assert found(extractor, "Node.js") == ["Node.js"]
    assert found(extractor, "PostgreSQL") == ["PostgreSQL"]
    assert found(extractor, "scikit-learn and sklearn") == ["scikit-learn"]


def test_ambiguous_names_need_their_exact_casing(extractor):
    assert found(extractor, "We value people who go to market and react quickly") == []
    assert found(extractor, "Backend in Go, frontend in React") == ["Go", "React"]
    assert found(extractor, "Time to Spark joy") == ["Apache Spark"]  # exact case is the trade-off


@pytest.mark.parametrize(
    ("text", "gone"),
    [
        ("No Java required.", ["Java"]),
        ("Java is not required.", ["Java"]),
        ("We do not require Kubernetes.", ["Kubernetes"]),
        ("Candidates don't need Terraform.", ["Terraform"]),
        ("You can work without Docker.", ["Docker"]),
        ("No prior experience with Rust needed.", ["Rust"]),
        ("No Java, Go or Rust required.", ["Java", "Go", "Rust"]),
        ("Java, Go and Rust are not required.", ["Java", "Go", "Rust"]),
    ],
)
def test_negation(extractor, text, gone):
    assert negated(extractor, text) == gone
    assert found(extractor, text) == []


def test_negation_stops_at_a_contrast_or_a_new_requirement(extractor):
    assert found(extractor, "No Java but strong Python") == ["Python"]
    assert negated(extractor, "No Java but strong Python") == ["Java"]

    text = "We do not require Kubernetes and need Docker"
    assert found(extractor, text) == ["Docker"]
    assert negated(extractor, text) == ["Kubernetes"]

    text = "Python is great, Java is not required"
    assert found(extractor, text) == ["Python"]
    assert negated(extractor, text) == ["Java"]


def test_negation_does_not_leak_across_sentences(extractor):
    text = "No Java required. Python and Docker are essential."
    assert found(extractor, text) == ["Python", "Docker"]
    assert negated(extractor, text) == ["Java"]


def test_a_skill_mentioned_both_ways_counts_as_present(extractor):
    out = extractor.extract("Python is a must. No Python 2 knowledge needed.")
    assert [s.skill for s in out.skills] == ["Python"]
    assert out.negated == []


def test_importance_inline(extractor):
    out = extractor.extract("Python and Kinesis are required. Terraform is a plus.")
    importance = {s.skill: s.importance for s in out.skills}
    assert importance == {
        "Python": "required",
        "Amazon Kinesis": "required",
        "Terraform": "nice_to_have",
    }


def test_importance_from_section_headings(extractor):
    text = (
        "Requirements:\n- Python\n- Docker\n\n"
        "Nice to have:\n- Terraform\n- Helm\n\n"
        "Responsibilities:\n- Run Kubernetes clusters"
    )
    importance = {s.skill: s.importance for s in extractor.extract(text).skills}
    assert importance == {
        "Python": "required",
        "Docker": "required",
        "Terraform": "nice_to_have",
        "Helm": "nice_to_have",
        "Kubernetes": "required",
    }


def test_empty_and_skill_free_text(extractor):
    assert extractor.extract("").skills == []
    assert extractor.extract("We are a friendly team that loves coffee.").skills == []
