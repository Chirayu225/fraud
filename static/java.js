
const form = document.getElementById("fraudForm");

const button = document.getElementById("predictBtn");

const buttonText = button.querySelector(".btn-text");

const result = document.getElementById("resultContent");

const statusText = document.querySelector(".result-bottom");


function showError(message) {

    result.className = "result-content";

    result.innerHTML = `
        <div class="scan-visual">
            <div class="scan-ring ring-one"></div>
            <div class="scan-ring ring-two"></div>
            <div class="scan-core">!</div>
        </div>

        <h3>Unable to analyze</h3>

        <p class="error-text">${message}</p>
    `;

    statusText.textContent = "Analysis error";
}


// Form submission

form.addEventListener("submit", async (event) => {

    event.preventDefault();

    if (!form.reportValidity()) return;


    // Collect form values

    const payload = Object.fromEntries(
        new FormData(form).entries()
    );


    // Convert values into numbers

    Object.keys(payload).forEach(key => {
        payload[key] = Number(payload[key]);
    });


    // Loading state

    button.disabled = true;

    buttonText.textContent = "Analyzing...";

    result.className = "result-content loading";

    result.innerHTML = `
        <div class="scan-visual">
            <div class="scan-ring ring-one"></div>
            <div class="scan-ring ring-two"></div>
            <div class="scan-core">✳</div>
        </div>

        <h3>Analyzing transaction</h3>

        <p>Running transaction through your trained model...</p>
    `;

    statusText.textContent = "Processing prediction";


    try {

        // Send data to Flask API

        const response = await fetch("/predict", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(payload)

        });


        // Get backend response

        const data = await response.json();


        if (!response.ok || !data.success) {
            throw new Error(
                data.error || "Something went wrong."
            );
        }


        // Check prediction

        const isFraud = data.prediction === 1;
        const probability = data.probability;
        const transactionType = form.querySelector("#type");
        const transactionDetails = [
            ["Transaction type", transactionType.selectedOptions[0].textContent.trim()],
            ["Transaction amount", payload.amount],
            ["Sender — old balance", payload.oldbalanceOrg],
            ["Sender — new balance", payload.newbalanceOrig],
            ["Receiver — old balance", payload.oldbalanceDest],
            ["Receiver — new balance", payload.newbalanceDest]
        ];


        // Display result

        result.className = `result-content ${
            isFraud ? "danger" : "success"
        }`;


        result.innerHTML = `

            <div class="scan-visual">

                <div class="scan-ring ring-one"></div>

                <div class="scan-ring ring-two"></div>

                <div class="scan-core">
                    ${isFraud ? "!" : "✓"}
                </div>

            </div>


            <p class="section-kicker">
                PREDICTION COMPLETE
            </p>


            <h3 class="result-label ${
                isFraud ? "bad" : "good"
            }">

                ${
                    isFraud
                    ? "Potential fraud detected"
                    : "Transaction looks legitimate"
                }

            </h3>


            <p class="result-sub">

                ${
                    isFraud
                    ? "The model classified this transaction as potentially fraudulent."
                    : "The model classified this transaction as non-fraudulent."
                }

            </p>


            <span class="result-chip">
                Predicted class: ${data.prediction}
            </span>


            ${
                probability === null
                ? ""
                : `
                    <div class="result-percent">
                        ${probability}%
                    </div>

                    <p>Estimated fraud probability</p>
                `
            }

            <dl class="transaction-details">
                ${
                    transactionDetails.map(([label, value]) => `
                        <div>
                            <dt>${label}</dt>
                            <dd>${value}</dd>
                        </div>
                    `).join("")
                }
            </dl>

        `;


        statusText.textContent = "Prediction generated";


    } catch (error) {

        showError(error.message);

    } finally {

        button.disabled = false;

        buttonText.textContent = "Analyze transaction";

    }

});
