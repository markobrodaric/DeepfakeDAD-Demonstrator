# Hiter zagon na Windows (v0.1.6)

1. Dvoklikni `DeepfakeDAD-Setup-v0.1.6.exe` in klikni **Install**. Python in knjižnice se uredijo samodejno, brez terminala ali administratorskih pravic. Program sam preveri NVIDIA GPU, sicer uporabi CPU. Za prvi zagon potrebuješ internet in priporočljivo do 12 GB prostega prostora.
2. Po namestitvi klikni **Launch DeepfakeDAD**. Pozneje ga odpreš prek bližnjice na namizju ali v meniju Start.
3. HCSI-Net je že izbran. Klikni **Download model**, če model še ni v predpomnilniku, nato **Start analysis**. Vse analize ostanejo na računalniku.
4. Če namestitev ne uspe, klikni **Open setup log** in pošlji izpis oziroma datoteko `%LOCALAPPDATA%\DeepfakeDAD\program\setup.log`. Znova zaženi Setup za popravilo. Ob napaki aplikacije poglej `%LOCALAPPDATA%\DeepfakeDAD\last_error.log`.

Ta kandidat je zgrajen za Windows 10/11 x64, vendar še ni preizkušen s celotno namestitvijo na Windows. Namestitveni program ni digitalno podpisan. Obstoječa razvojna mapa in njeno okolje `.venv` ostaneta nedotaknjena. Nameščeni modeli, nastavitve in rezultati se ponovno uporabijo. Knjižnice se pri prvem zagonu novega installerja namestijo v novo, zasebno okolje. Podrobnejša navodila so v `installer/README.md`.

## Za razvijalca

Za razvoj lahko še vedno uporabljaš `setup_windows.bat` in `run_windows.bat`. Če želiš objaviti nov installer z lastnim vzorčnim videom, video shrani kot `samples/default.mp4`, nato uporabi `python installer/build.py` (potrebuješ Go 1.22+) ali GitHub Actions workflow **Build Windows installer**. Končni `.exe` je v `dist/` oziroma med GitHub Actions artifacts. Ne objavljaj zasebnih videov, `.venv`, uteži ali lokalnih rezultatov.

## Privzeti video

Izberi svoj video z `Browse...` in klikni `Set as default`. Ob naslednjem zagonu bo samodejno izbran. `Reset default` povrne priloženi video. Če želiš zamenjati video tudi za vse uporabnike GitHub izdaje, ga shrani v `samples/default.mp4`. Izvirni `face_motion_test.mp4` obdrži za tehnične teste. Objavi samo video, za katerega imaš pravico do distribucije.

## Ocene

`Overall deepfake score` je sigmoid povprečja največjih surovih ocen obrazov na analiziranih sličicah, prikazan na lestvici 0–100 %. `Current frame score` je sigmoid največje surove ocene na trenutni sličici. Odstotki niso kalibrirane verjetnosti. Surova raziskovalna ocena ostane v CSV in JSON. Za primerjavo z originalno evalvacijo HCSI-Net uporabi način `Research (32 frames)` in primerjaj surove ocene.

## Odpiranje rezultatov

`Open results` odpre mapo trenutne analize v Windows Explorerju. Če je mapa premaknjena ali izbrisana, aplikacija ponudi odpiranje glavne mape z rezultati. Pri napaki zagona Explorerja prikaže pot in jo poskusi kopirati v odložišče.

Če je v0.1.5 odpovedala pri napaki `no such option: --only-binary`, zapri stari Setup in zaženi v0.1.6. Popravljeni so vsi ukazi za nameščanje knjižnic. Že preneseni veljavni zasebni Python se ponovno uporabi; ročno brisanje podatkov ali okolij ni potrebno.
