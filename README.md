# Vehicle Imagery for Python

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/vehicleimagery/vehicleimagery-python/main/docs/banner-dark.webp">
  <img src="https://raw.githubusercontent.com/vehicleimagery/vehicleimagery-python/main/docs/banner-light.webp" alt="A code change that replaces &quot;image = None&quot; with the image of an Audi RS 3" width="1000">
</picture>

Get the picture of a specific car in Python: name the brand, model and year, pick a factory paint color and a camera view, and the [Vehicle Imagery API](https://vehicleimagery.com) returns a link you can put into a page, a feed or a PDF.

- Python 3.9 or newer, no other packages
- Type hints for editors and type checkers
- Repeats a request after network problems, status 429 and 5xx
- Errors that tell you what to use instead

## Install

```bash
pip install git+https://github.com/vehicleimagery/vehicleimagery-python
```

## First image

```python
from vehicleimagery import VehicleImagery

vi = VehicleImagery()  # reads the key from the environment variable VI_API_KEY

image = vi.model_image("Volkswagen", "Golf")
print(image["image_url"])
```

`model_image` needs no year or trim. It takes the newest generation and tells you in `year`, `variant` and `trim` which car it chose.

## The exact car

A car has five parts: brand, model, year, variant (the body) and trim. Each step lists what exists.

```python
vi.years("Volkswagen", "Golf")                          # [1974, 1983, ..., 2019, 2024]
vi.variants("Volkswagen", "Golf", 2024)                 # ["Hatchback", ...]
vi.trims("Volkswagen", "Golf", 2024, "Hatchback")       # ["Life", ...]

golf = ("Volkswagen", "Golf", 2024, "Hatchback", "Life")
vi.views(*golf)                                         # ["front", "front_left", "left", ...]
vi.colors(*golf)                                        # ["default", "Arctic White", ...]

image = vi.image(*golf, "rear_right", color="Arctic White", width=1200, format="webp", shadow=True)
```

Everything after the view is an image option and is passed on as it is. The [documentation](https://vehicleimagery.com/documentation) lists all of them.

## A picture for every row of a stock list

```python
import csv
from vehicleimagery import NotFoundError, VehicleImagery

vi = VehicleImagery()

with open("stock.csv", newline="") as source:
    for row in csv.DictReader(source):
        try:
            image = vi.model_image(row["brand"], row["model"], year=row["year"], color=row["color"], width=800)
        except NotFoundError as error:
            print(f"{row['brand']} {row['model']}: unknown {error.not_found}, try {error.alternatives[:5]}")
            continue
        print(row["stock_number"], image["image_url"], image.get("errornotes", ""))
```

`errornotes` appears when the API replaced something. `F04` means that the color does not exist for this car and you got the original paint. `vi.error_notes()` explains every code.

## Errors

| Class | When |
| --- | --- |
| `NotFoundError` | 404: `not_found` names the part that does not exist, `alternatives` lists what does |
| `AuthenticationError` | 401: the key is missing or wrong |
| `PermissionDeniedError` | 403: your plan does not include this |
| `RateLimitError` | 429, after all repetitions |
| `APIError` | any other error status, and the base class of the four above |
| `APIConnectionError` | no answer: network problem or timeout |

All of them are a `VehicleImageryError`.

## Good to know

- Image links are signed and expire. Ask again when you need a fresh one, or keep the answer for up to seven days.
- Keep the key on your server. Only the image link belongs in the browser.
- `vi.request("/api/options")` reaches every path that has no method here.
- Settings: `VehicleImagery(api_key, base_url=..., timeout=30, max_retries=2)`.

## Get a key

Vehicle Imagery is a service for businesses: dealer websites, marketplaces, leasing platforms and automotive software. Tell us what you are building: [vehicleimagery.com/contact](https://vehicleimagery.com/contact).

Clients for other languages: [TypeScript](https://github.com/vehicleimagery/vehicleimagery-sdk), [PHP](https://github.com/vehicleimagery/vehicleimagery-php), [Go](https://github.com/vehicleimagery/vehicleimagery-go) and [short examples](https://github.com/vehicleimagery/car-image-api-examples) for Ruby, C#, Java and curl.

## License

[MIT](https://github.com/vehicleimagery/vehicleimagery-python/blob/main/LICENSE)
