"""Shared by the hooks that judge a Bash command: splits it into the commands it
runs, so text inside quotes, comments and heredocs is never taken for one."""

import re
import shlex

# the rest of the opening line still belongs to the command; closed inside `$( )`,
# the newline before `)` does too
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n?[ \t]*\2(?:\n(?=\s*\)))?(?=\n|\)|$)", re.DOTALL)
# stands in for a heredoc's body; NUL cannot appear in a typed command
PLACEHOLDER = re.compile("\0(\\d+)\0")
TOKEN = re.compile(
    r"""
      (?P<space>(?:[ \t\r]|\\\n)+)
    | (?P<comment>\#[^\n]*)
    | (?P<end>&&|\|\||[;|&\n])
    | (?P<subshell>[()])
    | (?P<word>(?:
          \$\((?:[^()]|\([^()]*\))*\)
        | \\.
        | '[^']*'
        | "(?:\\.|[^"\\])*"
        | [^\s;|&()'"\\]
        | ['"\\]
      )+)
    """,
    re.VERBOSE | re.DOTALL,
)
ENV_PREFIX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# words that run what follows them as the command: `if git commit`, `sudo git add`
PREFIX_WORDS = {"if", "then", "else", "elif", "while", "until", "do", "!", "{", "time", "sudo", "env", "nohup", "exec", "command"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}


def without_heredocs(command: str) -> tuple[str, list[str]]:
    bodies: list[str] = []

    def to_placeholder(found: re.Match[str]) -> str:
        bodies.append(found.group(4))
        return f" \0{len(bodies) - 1}\0 {found.group(3)}"

    return HEREDOC.sub(to_placeholder, command), bodies


def unquoted(word: str) -> str:
    try:
        return "".join(shlex.split(word))
    except ValueError:
        return word


def without_prefixes(words: list[str]) -> list[str]:
    while words and (words[0] in PREFIX_WORDS or ENV_PREFIX.match(words[0])):
        words = words[1:]
    return words


def commands_in(command: str) -> list[list[str]]:
    """Each command's words, in order. A subshell's edges are entries of their
    own, `["("]` and `[")"]`, so a caller can end its `cd` with it."""
    found: list[list[str]] = []
    words: list[str] = []
    for token in TOKEN.finditer(command):
        if token.lastgroup == "word":
            words.append(unquoted(token.group()))
        elif token.lastgroup in ("end", "subshell"):
            found.append(without_prefixes(words))
            words = []
            if token.lastgroup == "subshell":
                found.append([token.group()])
    found.append(without_prefixes(words))
    return [words for words in found if words]


def git_call(words: list[str]) -> tuple[list[str], list[str]]:
    """A git command's `-C` folders, and its words from the subcommand on."""
    folders, rest = [], words[1:]
    while rest and rest[0].startswith("-"):
        if rest[0] == "-C":
            folders += rest[1:2]
        rest = rest[2:] if rest[0] in GIT_OPTIONS_WITH_VALUE else rest[1:]
    return folders, rest
