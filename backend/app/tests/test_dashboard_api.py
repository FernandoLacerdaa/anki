from app.db.models import Concept, ConceptEdge, ConnectionOpportunity, Misconception, ReviewState, User


def test_graph_and_summary_empty_with_no_data(client):
    graph_response = client.get("/api/v1/dashboard/graph")
    assert graph_response.status_code == 200
    assert graph_response.json() == {"nodes": [], "edges": []}

    summary_response = client.get("/api/v1/dashboard/summary")
    assert summary_response.status_code == 200
    body = summary_response.json()
    assert body["concepts_total"] == 0
    assert body["mastery_avg"] == 0.0
    assert body["knowledge_gaps"] == []


def test_graph_includes_nodes_and_edges(client):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)

    a = Concept(user_id=user.id, name="A", status="active")
    b = Concept(user_id=user.id, name="B", status="active")
    db.add_all([a, b])
    db.commit()
    db.refresh(a)
    db.refresh(b)
    db.add(ConceptEdge(from_concept_id=a.id, to_concept_id=b.id, relation_type="prerequisite"))
    db.add(ReviewState(user_id=user.id, concept_id=a.id, knowledge_state="mastered", mastery=0.9))
    db.commit()
    db.close()

    response = client.get("/api/v1/dashboard/graph")
    body = response.json()
    assert len(body["nodes"]) == 2
    assert len(body["edges"]) == 1
    node_a = next(n for n in body["nodes"] if n["name"] == "A")
    assert node_a["knowledge_state"] == "mastered"
    assert node_a["mastery"] == 0.9
    node_b = next(n for n in body["nodes"] if n["name"] == "B")
    assert node_b["knowledge_state"] == "unknown"  # no ReviewState row yet


def test_summary_aggregates_misconceptions_and_connections(client):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)

    a = Concept(user_id=user.id, name="A", status="active")
    b = Concept(user_id=user.id, name="B", status="active")
    db.add_all([a, b])
    db.commit()
    db.refresh(a)
    db.refresh(b)

    db.add(Misconception(user_id=user.id, concept_id=a.id, description="wrong belief"))
    db.add(
        ConnectionOpportunity(
            concept_a_id=a.id,
            concept_b_id=b.id,
            connection_type="concept_to_concept",
            evidence="x",
            confidence=0.9,
            educational_value=0.5,
            transfer_potential=0.5,
            estimated_learning_gain=0.5,
            suggested_teaching_angle="x",
            difficulty="beginner",
            score_breakdown="{}",
            status="pending",
        )
    )
    db.commit()
    db.close()

    response = client.get("/api/v1/dashboard/summary")
    body = response.json()
    assert body["misconceptions_open"] == 1
    assert body["misconceptions_resolved"] == 0
    assert body["connections_discovered_total"] == 1
    assert body["connections_pending"] == 1


def test_summary_detects_knowledge_gap(client):
    db = client.SessionLocal()
    user = User(email="default@local", display_name="Default User")
    db.add(user)
    db.commit()
    db.refresh(user)

    weak_prereq = Concept(user_id=user.id, name="Weak Prereq", status="active")
    dependent = Concept(user_id=user.id, name="Dependent Concept", status="active")
    db.add_all([weak_prereq, dependent])
    db.commit()
    db.refresh(weak_prereq)
    db.refresh(dependent)

    db.add(ConceptEdge(from_concept_id=weak_prereq.id, to_concept_id=dependent.id, relation_type="prerequisite"))
    db.add(ReviewState(user_id=user.id, concept_id=weak_prereq.id, knowledge_state="recognized", mastery=0.1))
    db.commit()
    db.close()

    response = client.get("/api/v1/dashboard/summary")
    gaps = response.json()["knowledge_gaps"]
    assert len(gaps) == 1
    assert gaps[0]["concept_name"] == "Dependent Concept"
    assert gaps[0]["prerequisite_name"] == "Weak Prereq"
