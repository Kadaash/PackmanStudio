import time


class Timer:
    def __init__(self, name, print_on_exit=True, print_on_del=False):
        self.name = name
        self.totaltime = 0
        self.count = 0
        self.print_on_exit = print_on_exit
        self.print_on_del = print_on_del

    def __enter__(self):
        self.start = time.process_time()
        return self

    def __exit__(self, *args):
        self.end = time.process_time()
        self.count += 1
        self.interval = self.end - self.start
        self.totaltime += self.interval
        if self.print_on_exit:
            print(str(self))

    def __str__(self):
        if not self.count:
            return ""
        avg = self.totaltime/self.count
        return f"{self.name: <15} {self.interval:.3f}s cum:{self.totaltime:.3f}s count:{self.count} avg:{avg:.3f}s"

    def __del__(self):
        if self.print_on_del and self.count:
            print(str(self) + ' (del)')
