from enum import Enum


class MBPPToolOutput(str, Enum):
    SUCCESS = '"success": true'
    FALSE = '"success": false'
