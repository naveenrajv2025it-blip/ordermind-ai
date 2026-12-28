# OrderMind AI | 90-second recording plan

Use the [live app](https://ordermind-ai-ashy.vercel.app/) with synthetic data. Record a single app window. Sign in privately before starting.

| Time | On screen | Narration |
| --- | --- | --- |
| 0–10 s | Open **New order**. | “A bakery owner gets a message in Tanglish while serving customers. Can they take the order and spot missing ingredients before baking?” |
| 10–25 s | Select **Tanglish**. Type the example below or record it and check the Saaras transcript. Click **Parse order**. | “The customer wants two milk buns. Sarvam 105B pulls out the product, count and pickup request.” |
| 25–38 s | Pause on the unsaved draft. Check the name, quantity, unit and pickup. | “The owner can fix a mistake here. The order is still a draft.” |
| 38–55 s | Click **Review against catalog**. Show the recipe, available stock and shortage columns. | “Two buns need two times 45 grams of flour, so 90 grams. Compare that with what is actually on hand.” |
| 55–70 s | Show the disabled save button. Tick confirmation, click **Confirm and save order** once, wait for success, reload and open the saved test order. | “The owner confirms the order. It survives a reload. Stock is deducted only when production starts.” |
| 70–90 s | Open **Owner tools**. Choose **Draft from current shortages**. Compare one ingredient with the combined shortage. | “Gemma 4 on Token Factory drafts a shopping list across pending orders. The owner decides what to buy.” |

**Tanglish example**

> Customer name Demo Test. Product Milk Bun. Quantity 2 pieces. Innikki pickup venum.

If the draft needs clarification, correct the input and parse again. Use the exact product name **Milk Bun** and check that the quantity is 2 pieces. The seeded recipe also uses 50 ml milk, 12 g sugar, 8 g butter and 1.4 g yeast. Show the current stock figures. The purchase draft includes demand from other pending orders.

**Optional second feature** — In Owner tools select Tamil, enter “இன்று இரண்டு பால் பன் வேண்டும்.” and translate into English. Show the two texts together and check for “two milk buns today.”

## Recording checklist

- [ ] Use only synthetic orders. Check every screen for names, email addresses, phone numbers, addresses and real customer notes. Crop account details and unrelated rows.
- [ ] Close private tabs, developer tools, password managers, terminals and notifications. Keep credentials, keys, Supabase settings and browser autofill off screen.
- [ ] Rehearse through review only. Use a fresh synthetic label such as **Recording Test** for a new take. Each confirmed save creates real demand. Avoid duplicate saves, stock receipts and production.
- [ ] If using audio, check the microphone and record only the presenter. Describe typed input as typed. Allow time for live responses.
- [ ] Stop capture before sign-out. Review the entire export, including transitions, audio and thumbnail. Remove any private frames before sharing.
- [ ] Check playback in a signed-out window. Paste the viewable link into the README and submission fields.
