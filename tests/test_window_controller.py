from hud.window_controller import WindowController, WindowState


class FakeWindow:
    def __init__(self):
        self.visible = False
        self.destroyed = False
        self.on_top = False
        self.calls = []

    def show(self):
        self.calls.append("show")
        self.visible = True

    def hide(self):
        self.calls.append("hide")
        self.visible = False

    def restore(self):
        self.calls.append("restore")

    def destroy(self):
        self.calls.append("destroy")
        self.destroyed = True


def test_floating_transition_waits_for_ready_before_hiding_dashboard():
    dashboard = FakeWindow()
    floating = FakeWindow()
    controller = WindowController(dashboard, floating)

    assert controller.enter_floating()["ok"] is False
    assert controller.state is WindowState.DASHBOARD_VISIBLE
    assert "hide" not in dashboard.calls

    controller.mark_floating_ready()
    result = controller.enter_floating()

    assert result["ok"] is True
    assert controller.state is WindowState.FLOATING_VISIBLE
    assert dashboard.visible is False
    assert floating.visible is True


def test_restore_and_floating_close_do_not_shutdown_runtime():
    dashboard = FakeWindow()
    floating = FakeWindow()
    controller = WindowController(dashboard, floating)
    controller.mark_floating_ready()
    controller.enter_floating()

    result = controller.restore_dashboard()
    assert result["ok"] is True
    assert controller.state is WindowState.DASHBOARD_VISIBLE
    assert dashboard.visible is True
    assert floating.visible is False

    controller.enter_floating()
    controller.floating_closed()
    assert controller.state is WindowState.DASHBOARD_VISIBLE
    assert dashboard.visible is True
    assert controller.status_payload()["state"] == "DASHBOARD_VISIBLE"


def test_shutdown_blocks_future_transitions_and_destroys_floating_window():
    dashboard = FakeWindow()
    floating = FakeWindow()
    controller = WindowController(dashboard, floating)
    controller.shutdown()

    assert controller.state is WindowState.APPLICATION_SHUTDOWN
    assert floating.destroyed is True
    assert controller.enter_floating()["ok"] is False
