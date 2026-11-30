"""The simulator's fake Microsoft Graph (v1.0 shapes): what Max reads messages, members and files through."""

import pytest
from fastapi.testclient import TestClient

from teams_sim.cloud import bot_connector as bc
from teams_sim.cloud import store
from teams_sim.server import create_app

G = "/graph/v1.0"


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(db_path=tmp_path / "teams_sim.db", bot_url=None)) as c:
        yield c


def team_id(client, name):
    return next(t["id"] for t in client.get(f"{G}/teams").json()["value"] if t["displayName"] == name)


def channel(client, team, name):
    return next(c for c in client.get(f"{G}/teams/{team}/channels").json()["value"] if c["displayName"] == name)


def all_pages(client, url):
    out = []
    while url:
        page = client.get(url.replace("http://testserver", "")).json()
        out += page["value"]
        url = page.get("@odata.nextLink")
    return out


def test_teams_and_channels_where_max_is_installed(client):
    teams = {t["displayName"] for t in client.get(f"{G}/teams").json()["value"]}
    assert teams == {"Product Planning", "Procurement", "Sales"}
    chans = client.get(f"{G}/teams/{team_id(client, 'Product Planning')}/channels").json()["value"]
    by_name = {c["displayName"]: c for c in chans}
    assert by_name["Budget"]["membershipType"] == "private"                # Max was added to the private channel
    assert by_name["New models"]["id"] == "19:pp-models@thread.tacv2"      # the same id the bot activities use


def test_channel_messages_in_graph_shape_with_paging(client):
    team = team_id(client, "Product Planning")
    ch = channel(client, team, "New models")
    first = client.get(f"{G}/teams/{team}/channels/{ch['id']}/messages", params={"$top": 2}).json()
    assert len(first["value"]) == 2 and "@odata.nextLink" in first
    posts = all_pages(client, f"{G}/teams/{team}/channels/{ch['id']}/messages?$top=2")
    kickoff = next(m for m in posts if "Kick-off for the Raptor X9" in m["body"]["content"])
    assert kickoff["messageType"] == "message" and kickoff["replyToId"] is None
    assert kickoff["from"]["user"]["displayName"] == "Prince" and kickoff["body"]["contentType"] == "html"
    assert kickoff["channelIdentity"] == {"teamId": team, "channelId": ch["id"]}
    replies = all_pages(client, f"{G}/teams/{team}/channels/{ch['id']}/messages/{kickoff['id']}/replies?$top=50")
    assert {r["from"]["user"]["displayName"] for r in replies} >= {"Kenji Mori", "Sven Lund", "Rachitaa"}
    assert all(r["replyToId"] == kickoff["id"] for r in replies)


def test_mentions_become_at_tags(client):
    db = client.app.state.conn
    store.post(db, "prince", "channel", "pp-models", "@Rachitaa please check", mentions=["rachitaa"])
    team = team_id(client, "Product Planning")
    posts = all_pages(client, f"{G}/teams/{team}/channels/19:pp-models@thread.tacv2/messages?$top=50")
    m = next(p for p in posts if "please check" in p["body"]["content"])
    assert '<at id="0">Rachitaa</at>' in m["body"]["content"]
    assert m["mentions"][0]["mentioned"]["user"]["displayName"] == "Rachitaa"


def test_deleted_and_edited_messages(client):
    team = team_id(client, "Procurement")
    posts = all_pages(client, f"{G}/teams/{team}/channels/19:pr-suppliers@thread.tacv2/messages?$top=50")
    gone = [p for p in posts if p["deletedDateTime"]]
    assert gone and all(p["body"]["content"] == "" for p in gone)           # the 52,000 post: deleted, no text
    team = team_id(client, "Sales")
    posts = all_pages(client, f"{G}/teams/{team}/channels/19:sa-accounts@thread.tacv2/messages?$top=50")
    edited = next(p for p in posts if "+81 3-5555-0142" in p["body"]["content"])
    assert edited["lastEditedDateTime"]


def test_chats_and_members(client):
    chats = {c["id"]: c for c in client.get(f"{G}/chats").json()["value"]}
    assert chats["19:sync@thread.v2"]["chatType"] == "group" and chats["19:sync@thread.v2"]["topic"] == "New model sync"
    assert "19:prince-praga@unq.gbl.spaces" not in chats                   # Max isn't in that 1:1
    msgs = all_pages(client, f"{G}/chats/19:sync@thread.v2/messages?$top=50")
    assert any("6% cheaper" in m["body"]["content"] for m in msgs)
    members = client.get(f"{G}/chats/19:sync@thread.v2/members").json()["value"]
    assert {m["displayName"] for m in members} == {"Prince", "Praga", "Rachitaa"}
    assert all(m["userId"] == bc.guid("user", m["displayName"].split()[0].lower()) for m in members)
    team = team_id(client, "Product Planning")
    budget = client.get(f"{G}/teams/{team}/channels/19:pp-budget@thread.tacv2/members").json()["value"]
    assert {m["displayName"] for m in budget} == {"Prince", "Karthi"}      # who may see private content


def test_team_owners_have_the_owner_role(client):
    """Step 6: Stop is allowed for the asker or a team owner; Max learns the owners from Graph, like in real Teams."""
    roles = lambda url: {m["displayName"]: m["roles"] for m in client.get(url).json()["value"]}  # noqa: E731
    for team_name, owner in (("Product Planning", "Prince"), ("Procurement", "Praga"), ("Sales", "Rachitaa")):
        team = team_id(client, team_name)
        r = roles(f"{G}/teams/{team}/members")
        assert r.pop(owner) == ["owner"] and all(v == [] for v in r.values()), team_name
    team = team_id(client, "Product Planning")
    pricing = roles(f"{G}/teams/{team}/channels/19:pp-pricing@thread.tacv2/members")
    assert pricing["Prince"] == ["owner"] and pricing["Rachitaa"] == []
    budget = roles(f"{G}/teams/{team}/channels/19:pp-budget@thread.tacv2/members")
    assert budget == {"Prince": ["owner"], "Karthi": []}
    assert all(v == [] for v in roles(f"{G}/chats/19:sync@thread.v2/members").values())  # chats have no team owners
    m = client.get(f"{G}/teams/{team}/members").json()["value"][0]
    assert m["@odata.type"] == "#microsoft.graph.aadUserConversationMember" and m["tenantId"] == bc.TENANT_ID


def test_no_access_where_max_is_not(client):
    assert client.get(f"{G}/chats/19:prince-praga@unq.gbl.spaces/messages").status_code == 404
    assert client.get(f"{G}/teams/not-a-team/channels").status_code == 404


def test_channel_files_with_versions_and_content(client):
    team = team_id(client, "Procurement")
    folder = client.get(f"{G}/teams/{team}/channels/19:pr-suppliers@thread.tacv2/filesFolder").json()
    drive = folder["parentReference"]["driveId"]
    items = client.get(f"{G}/drives/{drive}/items/{folder['id']}/children").json()["value"]
    pp = next(i for i in items if i["name"] == "Parts prices.xlsx")
    assert pp["file"]["mimeType"].endswith("spreadsheetml.sheet") and pp["size"] > 1000
    assert pp["lastModifiedBy"]["user"]["displayName"] == "Praga"
    content = client.get(f"{G}/drives/{drive}/items/{pp['id']}/content")
    assert content.status_code == 200 and content.content[:2] == b"PK"
    versions = client.get(f"{G}/drives/{drive}/items/{pp['id']}/versions").json()["value"]
    assert [v["id"] for v in versions] == ["2.0", "1.0"]                    # newest first, like Graph
    old = client.get(f"{G}/drives/{drive}/items/{pp['id']}/versions/1.0/content")
    assert old.status_code == 200 and old.content != content.content


def test_files_have_a_sharepoint_web_url(client):
    team = team_id(client, "Procurement")
    folder = client.get(f"{G}/teams/{team}/channels/19:pr-suppliers@thread.tacv2/filesFolder").json()
    items = client.get(f"{G}/drives/{folder['parentReference']['driveId']}/items/{folder['id']}/children").json()["value"]
    pp = next(i for i in items if i["name"] == "Parts prices.xlsx")
    assert pp["webUrl"] == "https://thirdwave.sharepoint.com/sites/Procurement/Shared%20Documents/Suppliers/Parts%20prices.xlsx"
    team = team_id(client, "Product Planning")
    folder = client.get(f"{G}/teams/{team}/channels/19:pp-budget@thread.tacv2/filesFolder").json()
    items = client.get(f"{G}/drives/{folder['parentReference']['driveId']}/items/{folder['id']}/children").json()["value"]
    assert items and all(i["webUrl"].startswith("https://thirdwave.sharepoint.com/sites/Product%20Planning-Budget/")
                         for i in items)                                # a private channel has its own site


def test_the_directory_has_job_titles_and_departments(tmp_path):
    from fastapi.testclient import TestClient
    from teams_sim.server import create_app
    from teams_sim.cloud.bot_connector import guid
    c = TestClient(create_app(db_path=tmp_path / "sim.db", bot_url=None))
    users = c.get("/graph/v1.0/users").json()["value"]
    lena = next(u for u in users if u["displayName"] == "Lena Fischer")
    assert (lena["jobTitle"], lena["department"], lena["id"]) == ("controller", "Finance", guid("user", "lena"))
    assert c.get(f"/graph/v1.0/users/{lena['id']}").json()["department"] == "Finance"
    assert all(u["displayName"] != "Max" for u in users)
