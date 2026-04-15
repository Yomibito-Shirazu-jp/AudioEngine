param (
    [string]$Service = "all"
)

$projectId = "aidriven-mastering-fyqu"
$region = "asia-northeast1"
$imageRepo = "asia-northeast1-docker.pkg.dev/$projectId/cloud-run-source-deploy"

$services = @()

if ($Service -eq "all") {
    $services = @("Audition", "Concertmaster", "Deliberation", "Rendition-DSP", "Ui")
} else {
    $services = @($Service)
}

foreach ($srv in $services) {
    Write-Host "============================"
    Write-Host "Deploying $srv"
    Write-Host "============================"
    
    $lowercaseSrv = $srv.ToLower()
    $imagePath = "$imageRepo/$lowercaseSrv"
    
    # サービスごと（モノレポ用）のcloudbuild.yamlを動的に生成してビルド＆デプロイ
    $cloudbuild = @"
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args:
      - 'build'
      - '-t'
      - '$imagePath'
      - '-f'
      - '$srv/Dockerfile'
      - '.'
  - name: 'gcr.io/cloud-builders/docker'
    args:
      - 'push'
      - '$imagePath'
  - name: 'gcr.io/google.com/cloudsdktool/cloud-sdk:slim'
    entrypoint: gcloud
    args:
      - 'run'
      - 'deploy'
      - '$lowercaseSrv'
      - '--image'
      - '$imagePath'
      - '--region'
      - '$region'
      - '--allow-unauthenticated'
      - '--quiet'
images:
  - '$imagePath'
"@

    $tempYaml = "cloudbuild_temp_$lowercaseSrv.yaml"
    Set-Content -Path $tempYaml -Value $cloudbuild

    Write-Host "Submitting build to GCP..."
    gcloud builds submit . --config $tempYaml --project $projectId

    Remove-Item $tempYaml -ErrorAction SilentlyContinue
    Write-Host "Deploy of $srv finished.`n"
}

Write-Host "All deployments done!"
