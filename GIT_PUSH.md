git addGit push instructions (exact commands)

1) Initialize a new repository (if not already):

   git init
   git add .
   git commit -m "Initial commit: log analyzer, generator, web UI, docs"

2) Create a remote repository on GitHub (use browser) and then add remote and push:

   git remote add origin https://github.com/<your-username>/<repo-name>.git
   git branch -M main
   git push -u origin main

3) If you prefer SSH (and have SSH keys configured):

   git remote add origin git@github.com:<your-username>/<repo-name>.git
   git push -u origin main

4) If GitHub requires a token for HTTPS pushes, use a personal access token (PAT):

   git push https://<TOKEN>@github.com/<your-username>/<repo-name>.git

5) Common troubleshooting:
- Authentication errors: ensure your GitHub credentials or PAT are correct.
- Repository already exists: if you cloned earlier, simply `git pull` then `git push`.
- Large files or keys: check .gitignore to ensure you aren't committing cert/key files.

6) Recommended pre-push checklist:
- git status -> working tree clean
- git log --oneline -n 5 -> review commits
- Ensure .gitignore contains `sample.log`, `uploads/`, and `*.pem`/`*.key`

If you want, I can create a commit message template or a sample GitHub Actions CI file to run a basic lint or test step. Tell me and I will add it.
