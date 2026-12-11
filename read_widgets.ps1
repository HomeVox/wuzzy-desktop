# Reads the texts of the open Windows widget panel (weather lines only). Read-only.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$ids = @(Get-Process WidgetBoard,Widgets -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$seen = @{}
foreach ($id in $ids) {
    $cond = New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty, [int]$id)
    foreach ($window in $A::RootElement.FindAll([System.Windows.Automation.TreeScope]::Children, $cond)) {
        $all = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
        foreach ($e in $all) {
            $name = ($e.Current.Name -replace '\s+', ' ').Trim()
            if ($name -and $name.Length -lt 200 -and $name -match '°' -and -not $seen.ContainsKey($name)) {
                $seen[$name] = 1
                $name
            }
        }
    }
}
