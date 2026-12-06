"""The team room, ideas, trends, Autopilot, animations and what the team has learned."""
from ..pipeline import WorkflowError
from ..store import iso
from flask import abort
from flask import jsonify
from flask import request


def register(app, c):
    autopilot, cfg, guarded, learner, store, team, trends, youtube_stats = c.autopilot, c.cfg, c.guarded, c.learner, c.store, c.team, c.trends, c.youtube_stats

    # ---- the team room: meetings where the agents talk, and the ideas they end with -----------------------------------
    @app.get("/api/team")
    @guarded
    def team_state():
        return jsonify(team.state())

    @app.get("/api/team/history")
    @guarded
    def team_history():
        return jsonify(meetings=team.history())

    @app.get("/api/team/meetings/<int:meeting_id>")
    @guarded
    def team_past(meeting_id):
        found = team.past(meeting_id)
        if found is None:
            abort(404)
        return jsonify(found)

    @app.post("/api/team/meetings")
    @guarded
    def team_meeting():
        body = request.get_json(silent=True) or {}
        return jsonify(id=team.start(body.get("topic", ""), pitch=body.get("pitch", ""))), 202

    @app.post("/api/team/auto")
    @guarded
    def team_auto():
        team.set_auto(bool((request.get_json(silent=True) or {}).get("on")))
        return jsonify(team.state())

    @app.post("/api/ideas/<int:idea_id>/<action>")
    @guarded
    def idea_action(idea_id, action):
        if action not in ("use", "dismiss"):
            abort(404)
        idea = store.get_idea(idea_id)
        if idea is None:
            abort(404)
        store.set_idea_status(idea_id, "used" if action == "use" else "dismissed")
        learner.record("idea_used" if action == "use" else "idea_dismissed", idea=idea)
        store.log("chief", None, f'Owner {"picked" if action == "use" else "set aside"} the idea "{idea["title"][:60]}"')
        return jsonify(idea=store.get_idea(idea_id))

    # ---- trends: what is doing well on YouTube, and what the owner saw on TikTok --------------------------------------
    @app.get("/api/trends")
    @guarded
    def trends_state():
        return jsonify(trends.state())

    @app.post("/api/trends/check")
    @guarded
    def trends_check():
        return jsonify(trends.check())

    @app.post("/api/trends/notes")
    @guarded
    def trends_note():
        trends.add_note((request.get_json(silent=True) or {}).get("text"))
        return jsonify(trends.state()), 201

    @app.post("/api/trends/notes/<note_id>/remove")
    @guarded
    def trends_note_remove(note_id):
        if not trends.remove_note(note_id):
            abort(404)
        return jsonify(trends.state())

    # ---- autopilot: the team makes videos by itself; the owner only approves -------------------------------------------
    @app.post("/api/autopilot")
    @guarded
    def set_autopilot():
        before = autopilot.config()["on"]
        cfg = autopilot.set_config(request.get_json(silent=True) or {})
        if cfg["on"] != before:
            store.log("chief", None, f"Autopilot switched {'on: the team makes up to ' + str(cfg['per_day']) + ' video(s) a day by itself' if cfg['on'] else 'off'}")
        return jsonify(autopilot.status())

    @app.post("/api/autopilot/run")
    @guarded
    def run_autopilot():
        body = request.get_json(silent=True) or {}
        idea = store.get_idea(int(body["idea"])) if str(body.get("idea", "")).isdigit() else None
        if body.get("idea") and idea is None:
            abort(404)
        state, place = autopilot.request(idea) if idea else (("started", 0) if autopilot.start() else autopilot.request(autopilot._next_idea()))
        return jsonify({**autopilot.status(), "request": state, "place": place}), 202

    @app.post("/api/animate")
    @guarded
    def animate():
        """Make an animated cartoon about anything, now: Toon plans it, draws the characters and acts it out, Echo voices it."""
        body = request.get_json(silent=True) or {}
        topic = " ".join(str(body.get("topic") or "").split())[:700]
        if len(topic) < 3:
            raise WorkflowError("Write what the cartoon should be about.")
        meeting_id = store.create_meeting("Requested in Agent HQ", "owner", "owner", topic)
        idea_id = store.add_idea(meeting_id, (topic[:1].upper() + topic[1:])[:90],
                                 {"pitch": topic, "why": "The owner asked for it.", "format": "photos_to_video", "by": "owner"})
        store.update_meeting(meeting_id, status="done", summary="An animation the owner asked for.", finished_at=iso(cfg["CLOCK"]()))
        style = body.get("style") if body.get("style") in ("animated", "3d", "pictures", "meme") else "animated"
        state, place = autopilot.request(store.get_idea(idea_id), style=style)   # never refused: it waits in line if needed
        return jsonify({**autopilot.status(), "request": state, "place": place}), 202

    # ---- learning: what the team has learned from the owner's decisions ------------------------------------------------------
    @app.get("/api/learning")
    @guarded
    def learning_state():
        return jsonify(learner.state())

    @app.post("/api/learning/results")
    @guarded
    def learning_results():
        stats = youtube_stats()
        if stats is None:
            raise WorkflowError("Connect YouTube first: the results come from your own videos there.")
        read = learner.check_performance(stats)
        store.log("chief", None, f"Read the results of {read} video(s) on YouTube")
        return jsonify(learner.state())

    @app.post("/api/learning/reflect")
    @guarded
    def learning_reflect():
        learner.reflect()
        return jsonify(learner.state())

    @app.post("/api/learning/lessons/<int:lesson_id>/forget")
    @guarded
    def learning_forget(lesson_id):
        if not learner.forget(lesson_id):
            abort(404)
        store.log("chief", None, "Owner told the team to forget a lesson")
        return jsonify(learner.state())
