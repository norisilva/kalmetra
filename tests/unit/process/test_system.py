import subprocess

from kalmetra.adapters.process.system import DesktopFolder, process_running

NO_TASKS_IN_PORTUGUESE = "INFORMAÇÕES: Não há tarefas sendo executadas que correspondam aos critérios.\r\n".encode("cp850")


def answering(output: bytes):
    def run(arguments, **options):
        return subprocess.CompletedProcess(arguments, 0, stdout=output, stderr=b"")

    return run


def failing(error: Exception):
    def run(arguments, **options):
        raise error

    return run


def test_a_listed_program_is_running_whatever_the_case_of_its_name():
    listed = b'"f1_25.exe","4242","Console","1","3.512.004 K"\r\n'

    assert process_running("F1_25.exe", run=answering(listed))


def test_the_answer_in_the_console_language_is_read_without_failing():
    # tasklist writes in the console code page (850 in Portuguese), not UTF-8.
    assert not process_running("F1_25.exe", run=answering(NO_TASKS_IN_PORTUGUESE))


def test_when_the_list_cannot_be_read_the_program_is_taken_as_running_so_its_files_are_left_alone():
    assert process_running("F1_25.exe", run=failing(FileNotFoundError("tasklist")))
    assert process_running("F1_25.exe", run=failing(subprocess.TimeoutExpired("tasklist", 5)))


def test_the_list_is_asked_with_a_time_limit():
    asked = {}

    def run(arguments, **options):
        asked.update(options)
        return subprocess.CompletedProcess(arguments, 0, stdout=b"", stderr=b"")

    process_running("F1_25.exe", run=run)

    assert asked["timeout"] > 0 and "text" not in asked


def test_the_folder_is_made_if_needed_and_shown_in_the_file_manager(tmp_path):
    shown = []
    folder = DesktopFolder(tmp_path / "Kalmetra" / "recordings", show=shown.append)

    folder.open()

    assert folder.path.is_dir()
    assert shown == [folder.path]
