from packmancli.basecommand import BaseCommand

COMMAND = 'ui'


class UICommand(BaseCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description='User interface')
        return parser

    def get_example(self) -> (str, str):
        title = "User interface"
        description = f"{self.program_name} {COMMAND}"
        return title, description

    def run(self, args) -> int:
        import webbrowser
        from packmanweb.views import app
        import threading
        threading.Timer(0.2, lambda: webbrowser.open('http://127.0.0.1:5000/')).start()
        app.run(debug=False)
        return 0

