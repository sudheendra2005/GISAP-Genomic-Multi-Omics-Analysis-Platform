$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$sourcesRoot = Join-Path $repoRoot ".agents\third-party-sources"
New-Item -ItemType Directory -Force -Path $sourcesRoot | Out-Null

$sources = @{
    "mcp-awesome" = "https://github.com/punkpeye/awesome-mcp-servers.git"
    "skills-superpowers" = "https://github.com/obra/superpowers.git"
    "skills-anthropic" = "https://github.com/anthropics/skills.git"
    "skills-karpathy" = "https://github.com/multica-ai/andrej-karpathy-skills.git"
    "skills-ecc" = "https://github.com/affaan-m/ECC.git"
    "skills-ponytail" = "https://github.com/DietrichGebert/ponytail.git"
    "skills-caveman" = "https://github.com/JuliusBrussee/caveman.git"
    "skills-graphify" = "https://github.com/Graphify-Labs/graphify.git"
    "skills-planning-with-files" = "https://github.com/OthmanAdi/planning-with-files.git"
    "skills-taste" = "https://github.com/Leonxlnx/taste-skill.git"
    "skills-ui-ux-pro-max" = "https://github.com/nextlevelbuilder/ui-ux-pro-max-skill.git"
    "skills-matt-pocock" = "https://github.com/mattpocock/skills.git"
    "skills-gstack" = "https://github.com/garrytan/gstack.git"
    "skills-ffmpeg" = "https://github.com/kajisho5/ffmpeg-skill.git"
    "skills-motion" = "https://github.com/iart-ai/motion-skills.git"
    "skills-threejs" = "https://github.com/CloudAI-X/threejs-skills.git"
    "skills-awesome-video" = "https://github.com/zhuyansen/awesome-claude-video-skills.git"
    "skills-claude-shorts" = "https://github.com/AgriciDaniel/claude-shorts.git"
    "plugin-claude-mem" = "https://github.com/thedotmack/claude-mem.git"
    "plugin-wshobson-agents" = "https://github.com/wshobson/agents.git"
    "plugin-awesome-claude-code" = "https://github.com/hesreallyhim/awesome-claude-code.git"
    "plugin-repomix" = "https://github.com/yamadashy/repomix.git"
    "plugin-beads" = "https://github.com/gastownhall/beads.git"
    "plugin-vibe-kanban" = "https://github.com/BloopAI/vibe-kanban.git"
    "plugin-cc-switch" = "https://github.com/farion1231/cc-switch.git"
    "plugin-claude-hud" = "https://github.com/jarrodwatts/claude-hud.git"
    "plugin-headroom" = "https://github.com/headroomlabs-ai/headroom.git"
    "plugin-open-gamma" = "https://github.com/composio-community/open-gamma.git"
    "plugin-claude-code-router" = "https://github.com/musistudio/claude-code-router.git"
    "plugin-rtk" = "https://github.com/rtk-ai/rtk.git"
    "plugin-ghost-editor" = "https://github.com/kurbaitaev/ghost-editor.git"
    "plugin-motion-clone" = "https://github.com/LPengYang/MotionClone.git"
    "tool-yt-dlp" = "https://github.com/yt-dlp/yt-dlp.git"
    "tool-whisper" = "https://github.com/openai/whisper.git"
    "tool-hyperframes" = "https://github.com/heygen-com/hyperframes.git"
}

foreach ($name in $sources.Keys) {
    $destination = Join-Path $sourcesRoot $name
    if (Test-Path (Join-Path $destination ".git")) {
        Write-Host "Updating $name"
        git -C $destination pull --ff-only
    }
    else {
        Write-Host "Cloning $name"
        git clone --depth 1 $sources[$name] $destination
    }
}
