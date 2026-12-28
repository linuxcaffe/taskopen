% taskopenrc(5) Taskopen User Manual | Version 2.1

# NAME

taskopenrc - Configuration file for the **taskopen**(1) command

# SYNOPSIS

`$TASKOPENRC`

`$XDG_CONFIG_HOME/taskopen/taskopenrc`

`~/.task/config/taskopen.rc`

`~/.taskopenrc`

`taskopen -c /path/to/taskopenrc`

# DESCRIPTION

**taskopen** obtains its configuration data from a taskopenrc file from any of
the locations above. The first of these that exists is used: `$TASKOPENRC`,
`$XDG_CONFIG_HOME/taskopen/taskopenrc` (by default under `~/.config`),
`~/.task/config/taskopen.rc`, `~/.taskopenrc`.

Since version 2.0, taskopen follows a `.ini`-style configuration syntax with
sections, e.g.:

```
[Section]
key=value
```

A `#` at the start of a line begins a comment. In a value in double quotes, write `\"` for a
quote and `\\` for a backslash.

The config file defines the settings and actions for taskopen. Undefined
settings may be derived from environment variables (e.g. `$EDITOR`, unless the
file sets `EDITOR`). Command line arguments always take precedence over the config file and environment
variables.

The config file contains three sections specified below: General, Actions and
CLI.


## Section: General

This section defines general (default) settings of taskopen. The following keys
are available in this section and were already present in the perl version of
taskopen.

```
[General]
EDITOR = vim
path_ext = /usr/share/taskopen/scripts
taskbin = task
no_annotation_hook = "addnote $ID"
task_attributes = "priority,project,tags,description"
```

`path_ext`
: a folder added to the `PATH` of every command, for scripts of your own

`task_attributes`
: the text attributes that commands get as `$TASK_*`

`no_annotation_hook`
: what to run when the one task asked for has nothing to act on; `""` for nothing.
  In the `taskopen.rc` of **tw**, `taskopen-note $UUID`: choose from all of the task's
  annotations, or add one if it has none

Note that the config file can be used to specify defaults for any command line
option of taskopen, e.g.:

```
[General]
--sort = "urgency-,label+,annot+"
--active-tasks = "status.is:pending"
--debug = 0
```

## Section: Actions

This section specifies the actions as described **taskopen**(1). An action
consists of a name, a regex, a target, a command, valid modes and, optionally,
a filter command, an inline command and a label regex.

In order to specify these attributes for different actions, taskopen 2.0 uses
`.` in the config keys as separators. The first part then defines the name of
the action, e.g. `name.attribute = value`. The default values are listed below.

```
<name>.target = annotations
<name>.regex = ".*"
<name>.labelregex = ".*"
<name>.command = ""
<name>.modes = "normal,any,batch"
<name>.filtercommand = ""
<name>.inlinecommand = ""
```

Here is an example for specifying the default notes action from earlier
taskopen versions:

```
[Actions]
notes.regex = "Notes"
notes.command = "$EDITOR \"$HOME/tasknotes/$UUID.txt\""
```

Another example shows how to specify commands for editing and deleting
annotations that reference non-existing files:

```
[Actions]
edit.regex = ".*"
edit.command = "rawedit $UUID \"$ANNOTATION\""
edit.filtercommand = "test ! -e \"$FILE\""
delete.regex = ".*"
delete.command = "task $UUID denotate -- \"$ANNOTATION\""
delete.filtercommand = "test ! -e \"$FILE\""
```

It needn't be a link. This one acts on the annotation `call 555-0199 about the roof`:

```
[Actions]
call.regex = "(?i)call ([0-9-]+)"
call.command = "echo \"Dialling $LAST_MATCH\""
```

Note that taskopen is sensitive to the order in which the actions are specified.
This order determines the priority with which taskopen tries to apply the actions.
This priority can be changed by using the `--include` option. The built-in actions
_files_, _notes_ and _url_ come after all the actions in the config file, unless
the file configures them itself. An empty `modes` switches an action off, e.g.
`notes.modes = ""`.

A _labelregex_ must match the whole label: `call` doesn't match the label `callback`.
A _regex_ must match from the start of the text, but not up to its end; add `$` for that,
or begin with `.*?` to match anywhere.

Commands are run by the shell, with the placeholders as environment variables. Quote
them, as in `command = "xdg-open \"$FILE\""`, or a path with spaces falls apart.


## Section: CLI

This section can be used to define additional subcommands for the command line
interface of taskopen. It also allows the definition action groups that
simplify referencing multiple actions in the `--include` and `--exclude`
options (see **taskopen**(1)).

As an example, we can specify subcommands as aliases for simple access to the
edit and delete actions via `taskopen edit [filter]` and `taskopen delete
[filter]`, or specify a subcommand `taskopen cleanup [filter]` that includes both:

```
[CLI]
alias.edit = "normal --include=edit"
alias.delete = "normal --include=delete"
alias.cleanup = "any --include=edit,delete"
```

Regarding grouping, we can, e.g., define a group _cleanup_ to combine the edit
and delete action:

```
[CLI]
group.cleanup = "edit,delete"
```

By doing this, we can type `taskopen --include=cleanup` instead of `taskopen
--include=edit,delete`.

Moreover, the default subcommand can be changed:

```
[CLI]
default = any
```

Note that aliases can be used as default subcommand.
Yet, any `--config` within an aliases that is used as a default will be ignored.

## Environment variables

Taskopen evaluates the following environment variables to determine default
settings for some config keys.

* `$TASKOPENRC`: The config file to use, before any of the default locations.
* `$EDITOR`: The editor, unless the config file sets one.

# THE RULES IN TASKOPEN.RC

The `taskopen.rc` that comes with this fork (`tw -I taskopen` puts it in
`~/.task/config`, and never overwrites yours) has these actions, in this order.
Labels count in capitals too. Those marked _any_ are only offered by `taskopen any`.

| Action      | Annotation                    | What it does                          |
| :---------- | :---------------------------- | :------------------------------------ |
| `nb-folder` | `nb: notebook:folder/`        | lists the folder                      |
| `nb`        | `nb: notebook:note.md`        | shows the note                        |
| `nb-bare`   | `nb: note.md`                 | shows it, from the notebook tasknotes |
| `nb-edit`   | `nb: notebook:note.md`        | edits the note (_any_)                |
| `nb-web`    | `nb: notebook:note.md`        | opens it in nb-web (_any_)            |
| `ledger`    | `ledger: Payee 2026-12-01`    | shows the hledger transaction         |
| `url`       | `https://...` in any text     | opens the browser                     |
| `www`       | `www....` in any text         | opens the browser                     |
| `file`      | `file: /path/to/it`           | opens the file                        |
| `path`      | a path, with any label        | opens it, if it exists                |
| `file-edit` | a path, with any label        | edits the file (_any_)                |
| `note`      | any annotation                | shows it, to edit or delete (_any_)   |

`ledger` runs `ledger-show`, which finds the payee's transaction of that day, or else the
nearest within 31 days, and says so.

Each needs its program (**nb**, **hledger**, **xdg-open**); the others work without it. The
built-in actions _files_ and _notes_ are switched off there.


# MIGRATION

This sections lists examples of how old taskopen settings from before version
2.0 are converted into the new configuration format. Note that the general
settings only need to be converted into lower case.

| Taskopen 1.x config variable | Taskopen 2.0 config variable |
| :--------------------------- | :----------------------------|
| `EDITOR`                     | `EDITOR`                     |
| `TASK_BIN`                   | `taskbin`                    |
| `PATH_EXT`                   | `path_ext`                   |
| `DEBUG`                      | `--debug`                    |
| `NO_ANNOTATION_HOOK`         | `no_annotation_hook`         |
| `TASK_ATTRIBUTES`            | `task_attributes`            |
| `DEFAULT_FILTER`             | `--active-tasks`             |
| `DEFAULT_SORT`               | `--sort`                     |
| `BROWSER`, `BROWSER_REGEX`   | defined in custom action     |
| `FILE_CMD`, `FILE_REGEX`     | defined in custom action     |
| `NOTES_FOLDER`, `NOTES_EXT`, `NOTES_FILE`, `NOTES_CMD`, `NOTES_REGEX` | defined in custom action |
| `TEXT_REGEX`                 | defined in custom action     |
| `CUSTOM[0-9]+_REGEX`, `CUSTOM[0-9]+_CMD` | defined in custom action     |
| `DEFAULT-i`                  | via action or alias          |
| `DEFAULT-x`                  | via action or alias          |


# CREDITS & COPYRIGHTS

Copyright (C) 2010 - 2025, J. Schlatow

This is the fork by linuxcaffe, which follows J. Schlatow's taskopen and adds to it (see **NEWS**).

Taskopen is distributed under the GNU General Public License. See
*http://www.opensource.org/licenses/gpl-2.0.php* for more information.

Please also refer to the **AUTHORS** file for a list of contributors.

# SEE ALSO

**taskopen**(1)

This fork

:   *\<https://github.com/linuxcaffe/taskopen\>*

The original

:   *\<https://codeberg.org/jschlatow/taskopen/\>*

Its wiki

:   *\<https://codeberg.org/jschlatow/taskopen/wiki\>*


# REPORTING BUGS

Bugs in this fork may be reported at

:   *\<https://github.com/linuxcaffe/taskopen/issues\>*
