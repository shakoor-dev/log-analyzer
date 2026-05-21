# prepare_repo.ps1 - helper to initialize git repo and perform first push interactively
Param(
    [string]$remoteUrl
)

if (-not (Test-Path .git)){
    git init
    git add .
    git commit -m "Initial commit: log analyzer, generator, web UI, docs"
    Write-Host "Initialized local git repository and made initial commit"
} else {
    Write-Host ".git already exists, skipping init"
}

if (-not $remoteUrl){
    Write-Host "No remote URL provided. To add remote and push, run:`n git remote add origin https://github.com/<user>/<repo>.git`n git branch -M main`n git push -u origin main"
} else {
    git remote add origin $remoteUrl
    git branch -M main
    git push -u origin main
}

Write-Host "Done. If push failed due to credentials, use GitHub PAT or set up SSH keys."
