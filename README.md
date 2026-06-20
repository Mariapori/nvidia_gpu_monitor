# NVIDIA GPU Monitor

Graafinen työkalu NVIDIA GPU:n tilan tarkasteluun.

## Ominaisuudet

- **PyQt5**-pohjainen GUI
- **nvidia-smi CSV-tulostus** - käyttää `nvidia-smi --format=csv` -komennon tulostusta, joka on paljon luotettavampi kuin tekstimuotoinen nvidia-smi -tulostus
- **Jatkuva päivitys** - päivittää tiedot automaattisesti 1 sekunnin välein
- **Graafiset mittarit** - ympyrämuotoiset mittarit GPU-käytölle, lämpötilalle ja virralle
- **Muistipalkki** - visuaalinen muistin käyttöaste
- **Prosessitiedot** - näyttää GPU:n prosessit
- **Värikoodaus** - mittareiden värit muuttuvat kriittisten arvojen ylittyessä (vihreä → keltainen → punainen)

## Asennus

```bash
cd nvidia_gpu_monitor
pip install -r requirements.txt
```

## Käyttö

```bash
python main.py
```

## Vaatimukset

- NVIDIA-ajurit asennettuna
- `nvidia-smi` saatavilla polulla

