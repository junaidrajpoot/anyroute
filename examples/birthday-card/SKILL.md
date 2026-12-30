---
name: birthday-card
description: Makes an animated birthday card as one HTML file. Use when the user types /birthday-card with a name.
---

Make a birthday card for: $ARGUMENTS

1. If no name is given, ask for the name and stop.
2. Write one warm birthday message, 20 words or fewer. If the user said what the person likes, mention it.
3. Use the Write tool to save the HTML below as `birthday-card.html` in the current folder. Replace NAME with the name and MESSAGE with your message. Change nothing else.
4. Tell the user in one sentence that the card is ready and that they can double-click the file to open it.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Happy Birthday NAME</title>
<style>
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; overflow: hidden;
         background: linear-gradient(135deg, #ff7eb3, #ff9a5a, #ffd56b); font-family: system-ui, sans-serif; }
  .card { position: relative; z-index: 1; background: #fff; border-radius: 28px; padding: 48px 40px; margin: 20px; max-width: 460px; text-align: center;
          box-shadow: 0 24px 60px rgba(0,0,0,.25); animation: pop .8s ease-out; }
  .cake { font-size: 96px; animation: bounce 1.6s ease-in-out infinite; }
  h1 { color: #d6336c; font-size: 38px; margin: 16px 0; }
  p { color: #444; font-size: 20px; line-height: 1.5; margin: 0; }
  .bit { position: fixed; top: -40px; font-size: 28px; animation: fall linear infinite; }
  @keyframes pop { from { transform: scale(.3); opacity: 0; } }
  @keyframes bounce { 50% { transform: translateY(-14px); } }
  @keyframes fall { to { transform: translateY(110vh) rotate(360deg); } }
</style>
</head>
<body>
<div class="card">
  <div class="cake">🎂</div>
  <h1>Happy Birthday, NAME!</h1>
  <p>MESSAGE</p>
</div>
<script>
  for (let i = 0; i < 30; i++) {
    const bit = document.createElement("div");
    bit.className = "bit";
    bit.textContent = ["🎉", "🎈", "⭐", "🎁"][i % 4];
    bit.style.left = Math.random() * 100 + "vw";
    bit.style.animationDuration = 4 + Math.random() * 5 + "s";
    bit.style.animationDelay = -Math.random() * 9 + "s";
    document.body.appendChild(bit);
  }
</script>
</body>
</html>
```
