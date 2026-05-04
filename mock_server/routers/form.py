"""Form router - Serves HTML pages for browser automation scrapers."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()


@router.get("/form/auto-quote", response_class=HTMLResponse)
async def auto_quote_form():
    """Serve the auto insurance quote form."""
    return """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Auto Insurance Quote</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 600px; margin: 50px auto; padding: 20px; }
        .form-group { margin-bottom: 15px; }
        label { display: block; margin-bottom: 5px; font-weight: bold; }
        input, select { width: 100%; padding: 8px; box-sizing: border-box; }
        button { padding: 10px 20px; background: #007bff; color: white; border: none; cursor: pointer; }
        button:hover { background: #0056b3; }
        .hidden { display: none; }
        #cookie-banner { position: fixed; bottom: 0; left: 0; right: 0; background: #333; color: white; padding: 15px; }
        #cookie-accept { margin-left: 10px; }
        .price-box { border: 1px solid #ddd; padding: 15px; margin: 10px 0; border-radius: 5px; }
    </style>
</head>
<body>
    <div id="cookie-banner">
        We use cookies. <button id="cookie-accept">Accept</button>
    </div>

    <h1>Auto Insurance Quote</h1>
    <p>Fill in your details to get a personalized quote.</p>

    <script id="__APP_DATA__">
    {"partialQuoteId":"pq_demo_12345"}
    </script>

    <form id="quote-form">
        <fieldset>
            <legend>Vehicle Information</legend>
            <div class="form-group">
                <label for="brand-code">Brand Code</label>
                <input type="text" id="brand-code" name="brand_code" role="textbox" aria-label="Brand Code" placeholder="e.g. 0710">
            </div>
            <div class="form-group">
                <label for="model-code">Model Code</label>
                <input type="text" id="model-code" name="model_code" role="textbox" aria-label="Model Code" placeholder="e.g. 597">
            </div>
        </fieldset>

        <fieldset>
            <legend>Insurance Dates</legend>
            <div class="form-group">
                <label for="start-date">Insurance Start</label>
                <input type="text" id="start-date" name="start_date" role="textbox" aria-label="Insurance Start" placeholder="DD.MM.YYYY">
            </div>
            <div class="form-group">
                <label for="first-registration">First Registration</label>
                <input type="text" id="first-registration" name="first_registration" role="textbox" aria-label="First Registration" placeholder="DD.MM.YYYY">
            </div>
        </fieldset>

        <fieldset>
            <legend>Location & Financing</legend>
            <div class="form-group">
                <label for="zipcode">Zipcode</label>
                <input type="number" id="zipcode" name="zipcode" role="spinbutton" aria-label="Zipcode" placeholder="00100">
            </div>
            <div class="form-group">
                <label>Vehicle Financing</label>
                <label><input type="radio" name="financing" value="self" role="radio" aria-label="Self-financed"> Self-financed</label>
                <label><input type="radio" name="financing" value="lease" role="radio" aria-label="Leased"> Leased</label>
            </div>
        </fieldset>

        <div data-testid="forward-button">
            <button type="button" role="button" aria-label="Continue" onclick="nextStep()">Continue</button>
        </div>
    </form>

    <form id="personal-form" class="hidden">
        <fieldset>
            <legend>Personal Information</legend>
            <div class="form-group">
                <label for="birthdate">Birthdate</label>
                <input type="text" id="birthdate" name="birthdate" role="textbox" aria-label="Birthdate" placeholder="DD.MM.YYYY">
            </div>
        </fieldset>
        <div data-testid="forward-button">
            <button type="button" role="button" aria-label="Continue" onclick="nextStep2()">Continue</button>
        </div>
    </form>

    <form id="mileage-form" class="hidden">
        <fieldset>
            <legend>Mileage & Drivers</legend>
            <div class="form-group">
                <label for="annual-km">Annual Kilometers (in thousands)</label>
                <input type="text" id="annual-km" name="annual_km" role="textbox" aria-label="Annual Kilometers" placeholder="15">
            </div>
            <div class="form-group">
                <label>Additional Drivers</label>
                <label><input type="radio" name="additional_drivers" value="no" role="radio" aria-label="No additional drivers"> No additional drivers</label>
            </div>
        </fieldset>
        <div data-testid="forward-button">
            <button type="button" role="button" aria-label="Continue" onclick="nextStep3()">Continue</button>
        </div>
    </form>

    <form id="history-form" class="hidden">
        <fieldset>
            <legend>Insurance History</legend>
            <div class="form-group">
                <label for="bonus-malus">Bonus-Malus Class</label>
                <select id="bonus-malus" name="bonus_malus" role="combobox" aria-label="Bonus-Malus Class">
                    <option value="">Select...</option>
                    <option value="SF 0">SF 0</option>
                    <option value="SF 1">SF 1</option>
                    <option value="SF 2">SF 2</option>
                    <option value="SF 3">SF 3</option>
                    <option value="SF 4">SF 4</option>
                    <option value="SF 5">SF 5</option>
                    <option value="SF 6">SF 6</option>
                    <option value="SF 7">SF 7</option>
                    <option value="SF 8">SF 8</option>
                    <option value="SF 9">SF 9</option>
                    <option value="SF 10">SF 10</option>
                    <option value="SF 12">SF 12</option>
                    <option value="SF 15">SF 15</option>
                    <option value="SF 20">SF 20</option>
                    <option value="SF 25">SF 25</option>
                </select>
            </div>
            <div class="form-group">
                <label>Claims in last 3 years</label>
                <label><input type="radio" name="claims" value="no" role="radio" aria-label="No claims in last 3 years"> No claims</label>
            </div>
        </fieldset>
        <div data-testid="forward-button">
            <button type="button" role="button" aria-label="Continue" onclick="showResults()">Continue</button>
        </div>
    </form>

    <div id="results" class="hidden">
        <h2>Your Quote</h2>
        <div class="price-box" data-testid="select-base">
            <h3>Base Coverage</h3>
            <p data-testid="price-base">€450.00 / year</p>
            <button type="button" role="button" aria-label="Select">Select</button>
        </div>
        <div class="price-box" data-testid="select-full">
            <h3>Full Coverage</h3>
            <p data-testid="price-classic">€652.50 / year</p>
            <p data-testid="price-premium">€832.50 / year</p>
            <button type="button" role="button" aria-label="Select">Select</button>
        </div>
    </div>

    <script>
        function nextStep() {
            document.getElementById('quote-form').classList.add('hidden');
            document.getElementById('personal-form').classList.remove('hidden');
        }
        function nextStep2() {
            document.getElementById('personal-form').classList.add('hidden');
            document.getElementById('mileage-form').classList.remove('hidden');
        }
        function nextStep3() {
            document.getElementById('mileage-form').classList.add('hidden');
            document.getElementById('history-form').classList.remove('hidden');
        }
        function showResults() {
            document.getElementById('history-form').classList.add('hidden');
            document.getElementById('results').classList.remove('hidden');
        }
    </script>
</body>
</html>
    """
