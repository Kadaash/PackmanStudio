from ..uvrk_build import UVRKBuildCommand

# Deprecated alias for 'uvrk_build'
COMMAND = 'up_build'

class UPBuildCommand(UVRKBuildCommand):
    def add_subparser(self, subparsers):
        parser = subparsers.add_parser(COMMAND, description="DEPRECATED COMMAND - please use 'uvrk_build' or 'upwd_build' instead")
        parser.add_argument('-u', '--up_type', type=str, choices='uvrk', help='unified packaging type', required=True)
        self.parser_add_platform(parser)
        self.parser_add_input_file(parser, multiple=True)
        self.parser_add_ouput(parser)
        return parser
