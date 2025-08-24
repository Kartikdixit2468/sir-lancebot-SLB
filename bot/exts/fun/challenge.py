# bot/exts/fun/challenges.py
import discord
from discord.ext import commands
from discord.ext.commands import Cog, Context
from pathlib import Path
import json
import os
import tempfile
import subprocess
import json
import random

class CodingChallenges(Cog):
    """Cog for running coding challenges inside Discord."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_challenges = {}
        self.challenges_data = self.load_challenges()


    def load_challenges(self):
        """Loads the challenge data from a JSON file in resources."""
        try:
            file_path = Path("bot/resources/fun/problems.json")
            with file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            print(f"Loaded {len(data)} challenges from {file_path}.")
            return data
        except FileNotFoundError:
            print(f"Error: {file_path} not found! Please create the file.")
            return []
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON in {file_path}: {e}")
            return []


    def parse_code_block(self, content: str) -> str:
        """Parses a Discord code block to extract raw code."""
        if content.startswith("```") and content.endswith("```"):
            return "\n".join(content.strip("`").split("\n")[1:])
        return content

    @commands.command(name="challenge_python")
    async def challenge(self, ctx: Context):
        """Starts a new random coding challenge for the user."""
        user_id = ctx.author.id

        if not self.challenges_data:
            await ctx.send("No challenges available. Please check the problems.json file.")
            return

        selected = random.choice(self.challenges_data)
        self.active_challenges[user_id] = {
            "id": selected["id"],
            "title": selected["title"],
            "prompt": selected["prompt"],
            "test_cases": selected["test_cases"],
        }

        embed = discord.Embed(
            title=f"New Challenge: {selected['title']}",
            description=selected["prompt"],
            color=discord.Color.blue(),
        )
        embed.set_footer(text="Submit your solution with `.code_submission` followed by your code.")
        await ctx.send(embed=embed)

    @commands.command(name="code_submission")
    async def code_submission(self, ctx: Context, *, code_block: str):
        """Verifies the user's code against a test case for the active challenge."""
        user_id = ctx.author.id

        if user_id not in self.active_challenges:
            await ctx.send("You need to start a challenge first with `.challenge`.")
            return

        await ctx.send("Running your code...")

        user_code = self.parse_code_block(code_block)
        challenge_data = self.active_challenges[user_id]

        # Pick a random test case
        random_test_case = random.choice(challenge_data["test_cases"])
        test_input = random_test_case["input"]
        expected_output = random_test_case["expected_output"]

        # Temp files for user code and verifier
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".py") as temp_user_code:
            temp_user_code.write(user_code)
            user_code_path = temp_user_code.name

        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".py") as temp_verify_script:
            host_user_code_path = os.path.abspath(user_code_path)
            host_verify_script_path = os.path.abspath(temp_verify_script.name)

            container_user_code_path = "/usr/src/app/user_code.py"

            verification_script_content = f"""
import subprocess, sys, json
user_code_path = "{container_user_code_path}"
test_input = '''{test_input}'''
expected_output = '''{expected_output}'''

try:
    result = subprocess.run(
        [sys.executable, user_code_path],
        input=test_input,
        capture_output=True,
        text=True,
        timeout=10
    )
    actual_output = result.stdout.strip()
    result_dict = {{
        "input": test_input,
        "expected_output": expected_output,
        "actual_output": actual_output,
        "error_message": result.stderr.strip()
    }}
    if actual_output == expected_output.strip():
        result_dict["status"] = "PASSED"
    else:
        result_dict["status"] = "FAILED"
    print(json.dumps(result_dict))
except subprocess.TimeoutExpired:
    print(json.dumps({{"status": "TIMEOUT"}}))
except Exception as e:
    print(json.dumps({{"status": "ERROR", "message": str(e)}}))
"""
            temp_verify_script.write(verification_script_content)
            verify_script_path = temp_verify_script.name

        # Run inside docker
        docker_command = [
            "docker", "run", "--rm",
            "-v", f"{host_user_code_path}:/usr/src/app/user_code.py",
            "-v", f"{host_verify_script_path}:/usr/src/app/verify_solution.py",
            "python-runner",
            "python", "verify_solution.py"
        ]

        try:
            result = subprocess.run(
                docker_command,
                capture_output=True,
                text=True,
                timeout=20
            )
            output = result.stdout.strip()
            try:
                parsed_output = json.loads(output)
                status = parsed_output.get("status")
            except json.JSONDecodeError:
                await ctx.send(f"❌ Could not parse output: `{output}`")
                return

            if status == "PASSED":
                response = "✅ **Success!** Your code passed the test case."
                del self.active_challenges[user_id]
            elif status == "FAILED":
                response = (
                    f"❌ **Failed!**\n"
                    f"**Input:** `{parsed_output.get('input', 'N/A')}`\n"
                    f"**Expected Output:** `{parsed_output.get('expected_output', 'N/A')}`\n"
                    f"**Your Output:** `{parsed_output.get('actual_output', 'N/A')}`\n"
                    f"**Error:** `{parsed_output.get('error_message', 'N/A')}`"
                )
            elif status == "TIMEOUT":
                response = "❌ Your code took too long and timed out."
            elif status == "ERROR":
                response = f"❌ Error while running: `{parsed_output.get('message', 'N/A')}`"
            else:
                response = f"Unexpected output: `{output}`"

            await ctx.send(response)

        except subprocess.TimeoutExpired:
            await ctx.send("The Docker execution timed out.")
        except FileNotFoundError:
            await ctx.send("Docker not found. Please install it.")
        finally:
            os.unlink(user_code_path)
            os.unlink(verify_script_path)


# Required setup function so the bot can load this extension
async def setup(bot: commands.Bot):
    await bot.add_cog(CodingChallenges(bot))
