from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _read_script(name: str) -> str:
    return (ROOT / "scripts" / name).read_text(encoding="utf-8")


def test_background_cycle_logs_cost_before_bounded_service_cycle():
    script = _read_script("atlas_background_cycle.ps1")

    assert "CAPABILITY_ATLAS_HOME" in script
    assert "data\\logs" in script
    assert "background_task_stdout.log" in script
    assert "background_task_stderr.log" in script
    assert "-m atlas.cli cost status" in script
    assert "-m atlas.cli service cycle --max-tasks $MaxTasks" in script


def test_scheduled_task_installer_keeps_bounded_low_privilege_defaults():
    script = _read_script("install_atlas_scheduled_task.ps1")

    assert '$TaskName = "CapabilityAtlasBackground"' in script
    assert '$TaskPath = "\\CapabilityAtlas\\"' in script
    assert "$IntervalMinutes -lt 1" in script
    assert "$MaxTasksPerCycle -lt 1" in script
    assert "-MultipleInstances IgnoreNew" in script
    assert "-ExecutionTimeLimit (New-TimeSpan -Minutes 10)" in script
    assert "-WindowStyle Hidden" in script
    assert "-LogonType Interactive" in script
    assert "-RunLevel Limited" in script
    assert "free_only_by_default" in script


def test_scheduled_task_status_and_uninstall_scripts_are_non_interactive():
    status_script = _read_script("status_atlas_scheduled_task.ps1")
    uninstall_script = _read_script("uninstall_atlas_scheduled_task.ps1")

    assert "Get-ScheduledTask" in status_script
    assert "Get-ScheduledTaskInfo" in status_script
    assert "ConvertTo-Json" in status_script
    assert "Unregister-ScheduledTask" in uninstall_script
    assert "-Confirm:$false" in uninstall_script
    assert "ConvertTo-Json" in uninstall_script
