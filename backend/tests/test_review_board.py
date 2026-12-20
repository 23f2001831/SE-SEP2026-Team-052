"""Who sees what on the review board, what waits on whom (to_do), who can decide (can_decide), and the one
exception to "nobody reviews their own post": a team's only Manager (US8)."""

from sqlalchemy import select

from app.models import Campaign, CampaignHelper, ContentPiece, ContentVersion, Membership

POSTS = "/api/v1/review/posts"


def board(client, headers, **params):
    return {p["id"]: p for p in client.get(POSTS, params=params, headers=headers).json()}


def decide(client, headers, post_id, action="approve", reason="Looks good to me."):
    return client.post(f"{POSTS}/{post_id}/decision", json={"action": action, "reason": reason}, headers=headers)


def written_by(db, post_id, user_id):
    """Adds a version written by this user, so they count as one of the post's writers."""
    piece = db.get(ContentPiece, post_id)
    piece.versions.append(ContentVersion(number=len(piece.versions) + 1, body="A rewrite.", note="edited",
                                         created_by_id=user_id))
    db.flush()
    piece.current_version = piece.versions[-1]
    db.commit()
    return piece


def without_approvers(db, campaign_id):
    """Takes every Approver, main and helping, off a campaign."""
    campaign = db.get(Campaign, campaign_id)
    campaign.approver_id = None
    for helper in db.scalars(select(CampaignHelper).where(CampaignHelper.campaign_id == campaign_id,
                                                          CampaignHelper.role == "approver")):
        db.delete(helper)
    db.commit()


def second_manager(db, refs):
    """Makes Dev a Manager too, so manager@ is no longer the team's only one."""
    member = db.scalar(select(Membership).where(Membership.user_id == refs.users["dev"]))
    member.role = "manager"
    db.commit()


# ---------- what each post tells the viewer ----------


def test_posts_name_the_campaigns_approvers(client, auth, refs):
    """A post lists its campaign's Approvers, main and helping, so the board can say who it waits on."""
    post = board(client, auth("manager"))[refs.pieces["campus_instagram_review"]]
    assert post["approvers"] == ["approver@demo.dev", "dev@demo.dev"]


def test_an_approvers_to_do_is_what_they_can_review(client, auth, refs):
    """For an Approver, posts in review are decidable and on their to-do; posts awaiting sign-off are neither."""
    posts = board(client, auth("approver"))
    review, signoff = posts[refs.pieces["linkedin_review"]], posts[refs.pieces["campus_linkedin_signoff"]]
    assert review["can_decide"] and review["to_do"]
    assert not signoff["can_decide"] and not signoff["to_do"]


def test_a_manager_can_step_in_but_the_post_is_the_approvers_to_do(client, auth, refs):
    """A Manager can decide a post that waits for its Approver, but it is on the Manager's to-do only once it
    awaits sign-off."""
    posts = board(client, auth("manager"))
    review, signoff = posts[refs.pieces["linkedin_review"]], posts[refs.pieces["campus_linkedin_signoff"]]
    assert review["can_decide"] and not review["to_do"]
    assert signoff["can_decide"] and signoff["to_do"]


def test_a_campaign_with_no_approver_puts_its_posts_on_the_managers_to_do(client, db, auth, refs):
    """With no Approver on the campaign, its posts in review wait on the Managers."""
    without_approvers(db, refs.campaigns["spring"])
    post = board(client, auth("manager"))[refs.pieces["linkedin_review"]]
    assert post["approvers"] == [] and post["can_decide"] and post["to_do"]


def test_a_creators_to_do_is_what_was_sent_back(client, auth, refs):
    """For a Creator, posts sent back on their campaigns are on their to-do; they never decide anything."""
    posts = board(client, auth("creator"))
    assert posts[refs.pieces["instagram_changes"]]["to_do"]
    assert not posts[refs.pieces["linkedin_review"]]["to_do"]
    assert not any(p["can_decide"] for p in posts.values())


# ---------- dropped posts ----------


def test_creators_see_their_campaigns_dropped_posts(client, auth, refs):
    """Maya sees the dropped post on her campaign, so it never silently disappears; the Approver doesn't."""
    dropped = refs.pieces["campus_facebook_rejected"]
    assert dropped in board(client, auth("maya"), status="rejected")
    assert board(client, auth("approver"), status="rejected") == {}


def test_creators_dont_see_other_campaigns_dropped_posts(client, auth, refs):
    """creator@ isn't on Back-to-campus, so its dropped post isn't on their board."""
    assert refs.pieces["campus_facebook_rejected"] not in board(client, auth("creator"))


# ---------- the only Manager and their own posts ----------


def test_the_only_manager_signs_off_their_own_post_after_the_approver(client, db, auth, refs):
    """The team's only Manager wrote a post: the Approver reviews it first, then the Manager may sign it off."""
    post_id = refs.pieces["linkedin_review"]
    written_by(db, post_id, refs.users["manager"])
    assert decide(client, auth("manager"), post_id).status_code == 403  # the Approver goes first
    assert not board(client, auth("manager"))[post_id]["can_decide"]
    assert decide(client, auth("approver"), post_id).json()["status"] == "awaiting_signoff"
    assert board(client, auth("manager"))[post_id]["can_decide"]
    res = decide(client, auth("manager"), post_id, reason="Signing off, nobody else can.")
    assert res.status_code == 200 and res.json()["status"] == "approved"


def test_the_only_manager_decides_their_own_post_when_no_approver_is_on_it(client, db, auth, refs):
    """With no Approver on the campaign there is no one else, so the only Manager may decide their own post."""
    post_id = refs.pieces["linkedin_review"]
    written_by(db, post_id, refs.users["manager"])
    without_approvers(db, refs.campaigns["spring"])
    assert board(client, auth("manager"))[post_id]["to_do"]
    assert decide(client, auth("manager"), post_id).json()["status"] == "approved"


def test_with_two_managers_nobody_signs_off_their_own_post(client, db, auth, refs):
    """Once there is a second Manager, the exception is gone: manager@ can't sign off their own post."""
    post_id = refs.pieces["campus_linkedin_signoff"]
    written_by(db, post_id, refs.users["manager"])
    second_manager(db, refs)
    assert not board(client, auth("manager"))[post_id]["can_decide"]
    assert decide(client, auth("manager"), post_id).status_code == 403
    assert decide(client, auth("dev"), post_id).json()["status"] == "approved"


def test_the_exception_is_only_for_managers(client, db, auth, refs):
    """An Approver who wrote a post still can't review it, even with no one else to do it."""
    post_id = refs.pieces["linkedin_review"]
    written_by(db, post_id, refs.users["approver"])
    assert decide(client, auth("approver"), post_id).status_code == 403
