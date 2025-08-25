# bot/exts/fun/wordle.py

from random import choice
from pathlib import Path
from discord.ext import commands
from bot.bot import Bot
from discord.ext.commands import Cog, Context


class WordleGame(Cog):
    """Play Wordle in Discord with a word file."""
    """
    Play Wordle in Discord with a word file.
    Note:
        Game state is stored in memory and will be lost if the bot restarts.
        Users' ongoing games will not persist across restarts.
    """

    def __init__(self, bot: Bot):
        self.bot = bot
        self.games = {}  # {user_id: {"word": str, "tries": int}}
        self.wordlist = self.load_wordlist()


    def load_wordlist(self):

        # Reads a file containing a list of words, filters for 5-letter words.
        file_path = Path("bot/resources/fun/wordle_words.txt")
        if not file_path.exists():
            raise FileNotFoundError(f"The file '{file_path}' was not found.")

        five_letter_words = [
            line.strip().lower()
            for line in file_path.read_text(encoding="utf8").splitlines()
            if len(line.strip()) == 5
        ]

        if not five_letter_words:
            raise ValueError("No 5-letter words found in the provided file.")
        
        return five_letter_words


    @commands.command(name="wordle")
    async def start_wordle(self, ctx: Context):
        """Start a new Wordle game."""
        
        secret_word = choice(self.wordlist)
        self.games[ctx.author.id] = {"word": secret_word, "tries": 0}
        await ctx.send(
            f"{ctx.author.mention}, a new Wordle game has started! "
            f"Guess a 5-letter word using `.guess <word>`."
        )

    @commands.command(name="guess")
    async def guess_word(self, ctx: Context, word: str):
        """Guess a word in the current Wordle game."""
        if word is None:
            await ctx.send("Please provide a 5-letter word to guess. Usage: `.guess <word>`")
            return
        
        user_id = ctx.author.id
        if user_id not in self.games:
            await ctx.send("You haven't started a game yet! Type `.wordle` to start.")
            return

        game = self.games[user_id]
        secret = game["word"]
        word = word.lower()

        if len(word) != 5:
            await ctx.send("Your guess must be a 5-letter word!")
            return

        if word == secret:
            await ctx.send(
                f"🎉 Congrats {ctx.author.mention}! You guessed the word **{secret.upper()}** "
                f"in {game['tries']} tries!"
            )
            del self.games[user_id]
            return
        
        game["tries"] += 1

        # Emoji feedback
        feedback = ""
        for i, char in enumerate(word):
            if char == secret[i]:
                feedback += "🟩 "
            elif char in secret:
                feedback += "🟨 "
            else:
                feedback += "⬜ "

        await ctx.send(f"{ctx.author.mention} {feedback} (Try {game['tries']}/6)")

        if game["tries"] >= 6:
            await ctx.send(f"Game over! The word was **{secret.upper()}**")
            del self.games[user_id]

# Setup function
async def setup(bot: Bot) -> None:
    """Load the Wordle cog."""
    await bot.add_cog(WordleGame(bot))
