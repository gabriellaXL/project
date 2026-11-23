def test_course_and_knowledge_point_tree_lifecycle(client):
    # Create course
    res = client.post(
        "/api/v1/courses",
        json={"name": "数据库系统概论", "code": "CS302", "semester": "2026秋", "instructor": "王教授"},
    )
    assert res.status_code == 201
    course_id = res.json()["id"]

    # Duplicate course returns 409 CONFLICT
    dup = client.post(
        "/api/v1/courses",
        json={"name": "数据库系统概论", "semester": "2026秋"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"

    # Create 3-level tree: Ch6 -> 6.2 -> BCNF
    r1 = client.post(f"/api/v1/courses/{course_id}/knowledge-points", json={"name": "第6章 关系数据理论", "chapter_code": "Ch6"})
    assert r1.status_code == 201
    kp_root = r1.json()["id"]

    # Duplicate root-level name must return 409 CONFLICT
    dup_root = client.post(f"/api/v1/courses/{course_id}/knowledge-points", json={"name": "第6章 关系数据理论"})
    assert dup_root.status_code == 409
    assert "同一父节点下" in dup_root.json()["error"]["message"]

    r2 = client.post(
        f"/api/v1/courses/{course_id}/knowledge-points",
        json={"parent_id": kp_root, "name": "6.2 规范化", "chapter_code": "Ch6.2"},
    )
    assert r2.status_code == 201
    kp_mid = r2.json()["id"]

    r3 = client.post(
        f"/api/v1/courses/{course_id}/knowledge-points",
        json={"parent_id": kp_mid, "name": "BCNF", "chapter_code": "Ch6.2.3"},
    )
    assert r3.status_code == 201
    kp_leaf = r3.json()["id"]

    # Same name under DIFFERENT parent chapters is allowed
    r_ch7 = client.post(f"/api/v1/courses/{course_id}/knowledge-points", json={"name": "第7章 数据库设计", "chapter_code": "Ch7"})
    assert r_ch7.status_code == 201
    kp_ch7 = r_ch7.json()["id"]

    ov1 = client.post(f"/api/v1/courses/{course_id}/knowledge-points", json={"parent_id": kp_root, "name": "概述"})
    ov2 = client.post(f"/api/v1/courses/{course_id}/knowledge-points", json={"parent_id": kp_ch7, "name": "概述"})
    assert ov1.status_code == 201
    assert ov2.status_code == 201

    # Duplicate name under SAME parent must return 409
    ov_dup = client.post(f"/api/v1/courses/{course_id}/knowledge-points", json={"parent_id": kp_root, "name": "概述"})
    assert ov_dup.status_code == 409

    # Cycle detection: setting root's parent to its descendant leaf must fail with 400
    cyc = client.put(f"/api/v1/knowledge-points/{kp_root}", json={"parent_id": kp_leaf})
    assert cyc.status_code == 400
    assert cyc.json()["error"]["code"] == "BAD_REQUEST"

    # Delete middle node without cascade promotes leaf to root
    del_mid = client.delete(f"/api/v1/knowledge-points/{kp_mid}?cascade_children=false")
    assert del_mid.status_code == 204

    tree = client.get(f"/api/v1/courses/{course_id}/knowledge-points?format=tree").json()
    ch6_node = next(n for n in tree["items"] if n["id"] == kp_root)
    child_ids = {c["id"] for c in ch6_node["children"]}
    assert kp_leaf in child_ids

    # Delete Ch7 with cascade_children=true deletes Ch7 and its child
    del_ch7 = client.delete(f"/api/v1/knowledge-points/{kp_ch7}?cascade_children=true")
    assert del_ch7.status_code == 204
    flat_ids = {n["id"] for n in client.get(f"/api/v1/courses/{course_id}/knowledge-points?format=flat").json()["items"]}
    assert kp_ch7 not in flat_ids
    assert ov2.json()["id"] not in flat_ids
