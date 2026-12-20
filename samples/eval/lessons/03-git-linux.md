# Git and Linux Command Basics

## Starting a small repository

Git records changes inside a project directory. Create a working folder, initialize the repository and read its status:

```sh
mkdir -p notes
cd notes
git init
git status
```

The `git status` command prints the current branch and the state of tracked and untracked files. File names shown by the command come from the directory where Git is running.

## Copying a missing file

The `cp` command copies a source file to a destination. If the source does not exist, the command reports an error. Run the following command to see the expected error message:

```sh
cp missing.txt backup.txt
```

Expected output:

```text
cp: cannot stat 'missing.txt': No such file or directory
```

In that case the copy did not succeed, so no `backup.txt` file is created.

## Checking directory contents

The `ls` command lists entries in a directory. Passing `-a` also shows hidden names beginning with a dot. The short command below uses a simple option without a pipeline:

```sh
ls -a
```

Read the output from the current directory before moving to another folder.
