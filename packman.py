#!/usr/bin/env python3

import argparse
import sys
import time
import pkgutil
from pathlib import Path

import packmancli
from packmancli.basecommand import BaseCommand
from packmanlib import PackmanError, about

PROGRAM_NAME = Path(__file__).name


def main( args=None ):
    parser = argparse.ArgumentParser(prog=PROGRAM_NAME,
                                     description=f'Packman v{about.__version__}',
                                     formatter_class=argparse.RawTextHelpFormatter)
    BaseCommand.parser_add_common(parser)
    subparsers = parser.add_subparsers(help='Detailed command usage: <command> -h', dest='command', required=True)

    examples = f"Examples:\n"
    all_commands = {}

    package = packmancli
    prefix = package.__name__ + "."
    for importer, modname, ispkg in pkgutil.iter_modules(package.__path__, prefix):
        if not ispkg:
            continue
        module = __import__(modname, fromlist="dummy")
        command_class = module.command_class
        if command_class:
            command = command_class(PROGRAM_NAME)
            new_subparser = command.add_subparser(subparsers)
            all_commands[new_subparser.prog.split()[1]] = command
            title, description = command.get_example()
            examples += f"    {title}\n"
            for line in description.splitlines():
                examples += f"        {line}\n"
            examples += "\n"
        else:
            print(f"Error: 'command_class' not found in '{module.__name__}'")
            return 1
    parser.epilog = examples
    if args:
        # ensure argument passed are strings
        args = [ str(x) for x in args ]
    args = parser.parse_args(args)
    BaseCommand.args_consolidate(args)
    start_time = time.time()

    # execute command
    try:
        exit_code = all_commands[args.command].run(args)
    except PackmanError as e:
        exit_code = 1
        print(f"Error: {e}")
    except Exception as e:
        exit_code = 1
        print(f"Error: {e}")
        raise e

    if args.exectime:
        print(f"--- {time.time() - start_time} seconds ---")
    return exit_code


if __name__ == '__main__':
    exit_code = main()
    sys.exit(exit_code)

