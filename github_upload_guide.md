# GitHub Upload Guide

Follow these steps to upload your project to GitHub.

## 1. Delete the old virtual environment

Before you start, make sure to delete the `.venv` folder. It is not needed and should not be uploaded to GitHub.

## 2. Initialize Git and Upload

Open a terminal in the project folder and run the following commands one by one:

```bash
# Initialize a new git repository
git init

# Add all files to the staging area
git add .

# Commit the files
git commit -m "Initial commit: Add blackhole game"

# Add the remote repository
git remote add origin https://github.com/milk1014/blackhole_game.git

# Push the files to the remote repository
git push -u origin master
```

**Note:** If your default branch is `main` instead of `master`, you might need to use the following commands instead for the last two steps:

```bash
# Add the remote repository
git remote add origin https://github.com/milk1014/blackhole_game.git

# Rename the branch to main
git branch -M main

# Push the files to the remote repository
git push -u origin main
```

After running these commands, your code will be available on your GitHub repository.
