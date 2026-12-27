param([string]$Dir,[string]$Out,[int]$Part=0,[int]$Of=1)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
[void][Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
$as=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Wait-Op($op,$t){$k=$as.MakeGenericMethod($t).Invoke($null,@($op));$k.Wait();$k.Result}
$en=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$i=0;$res=New-Object System.Collections.Generic.List[string]
foreach($f in Get-ChildItem $Dir -Filter *.png|Sort-Object Name){ if(($i++ % $Of) -ne $Part){continue}
 try{$s=Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile]);$st=Wait-Op ($s.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
 $d=Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder]);$b=Wait-Op ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $r=Wait-Op ($en.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult]);$st.Dispose()
 $res.Add($f.BaseName+"`t"+(($r.Lines|%{$_.Text}) -join ' | '))}catch{$res.Add($f.BaseName+"`tERR "+$_.Exception.Message)}}
[IO.File]::WriteAllLines($Out,$res)
