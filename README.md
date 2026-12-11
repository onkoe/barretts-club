# Barrett's Club

A completely-custom theme for my website, [Barrett's Club](https://barretts.club)!

## Development

1. Before you can do anything, you'll need to install Pixi. Follow the instructions [on their website](https://pixi.prefix.dev/latest/#installation).
1. Go ahead and `git clone` the repo!
1. Run: `pixi s`. Please ensure you do so every time you need to perform development tasks.
1. Run `zola serve` and get to hacking!

**Bonus Tip**:

- Run this if you're on `fish`:

```console
$ zola completion fish > ~/.config/fish/completions/zola.fish
(no output)
```

## Social cards

GitHub Actions and Netlify generate social cards after Zola builds. To run the same build locally with Python 3.12 and Pixi installed:

```sh
python3 -m venv .pixi/social-cards
.pixi/social-cards/bin/python -m pip install -r requirements.txt
pixi run --locked zola build
.pixi/social-cards/bin/python scripts/social_cards.py
```

Each page gets a `social-card.png` alongside its `index.html` in `public/`. The card uses the front matter `title`, `description`, and publication `date` when available. Set `card_subtitle` under `[extra]` to override the description on the card, or set it to `""` to hide it.

## License

This project is dual-licensed under the wonderful Sam Hocevar's WTFPL and the lame-ass MIT license. You may pick either of these. Please see the LICENSE files in the repo for more information.

`SPDX-License-Identifier: WTFPL OR MIT`

Keep in mind that individual articles may be licensed differently. If so, a note will be included at the bottom of the article.

## Contributions

Feel free to PR if you notice any issues (or even if you want to contribute an article)! Otherwise, make an issue so I can take a look! :)
