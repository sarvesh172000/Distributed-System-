"use strict";

// ===== Create a closure to track submission count =====
const submissionTracker = (() => {
    let submissionCount = 0;
    return () => {
        submissionCount++;
        // Log the submission count each time the form is submitted
        console.log(`Form has been successfully submitted ${submissionCount} time(s).`);
        return submissionCount;
    };
})();


// Main event listener for the form submission
document.getElementById("blogForm").addEventListener("submit", (e) => {
    e.preventDefault();

    // ===== Javascript validation function using an arrow function =====
    const validateForm = () => {
    const blogContent = document.getElementById('content').value;
    const termsChecked = document.getElementById('terms').checked;
    const categorySelected = document.getElementById('category').value;
    const emailValue = document.getElementById('email').value;

        // 1a: Verify blog content is more than 25 characters.
        if (blogContent.trim().length <= 25) {
            alert("Blog content should be more than 25 characters.");
            return false;
        }

        // 1b: Verify the terms and conditions checkbox is checked.
        if (!termsChecked) {
            alert("You must agree to the terms and conditions.");
            return false;
        }

        // Verify a category has been selected.
        if (!categorySelected) {
            alert("Please select a category.");
            return false;
        }

        // Email format validation
        const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailPattern.test(emailValue)) {
            alert("Please enter a valid email address.");
            return false;
        }

        return true;
    };

    if (!validateForm()) {
        return;
    }

    console.log("Validation successful!");

    const form = e.target;
    const formData = {
        title: form.title.value,
        author: form.author.value,
        email: form.email.value,
        content: form.content.value,
        category: form.category.value,
    };

    // ===== Use the spread operator to add a submissionDate =====
    const updatedFormData = {
        ...formData,
        submissionDate: new Date().toISOString()
    };
    console.log("--- Spread Operator (Updated Object) ---");
    console.log(updatedFormData);
    console.log("--------------------------------------------\n");


    // ===== Convert the form data into a JSON string =====
    const jsonString = JSON.stringify(updatedFormData);
    console.log("--- JSON String ---");
    console.log(jsonString);
    console.log("---------------------------\n");

    const parsedObject = JSON.parse(jsonString);

    // ===== Use object destructuring to extract title and email =====
    const { title, email } = parsedObject;
    console.log("--- Destructuring ---");
    console.log(`Title: ${title}`);
    console.log(`Email: ${email}`);
    console.log("----------------------------\n");


    // ===== Log the submission count using the closure =====
    console.log("--- Submission Count (Closure) ---");
    const newId = `post-${submissionTracker()}`;
    console.log("------------------------------------------\n\n");
    
    // Create the final data object with the unique ID
    const finalPostData = { ...parsedObject, id: newId };
    

    // Add the submitted post to the visual list on the page
    addPostToUI(finalPostData);

    form.reset();
});

// ===== HELPER FUNCTIONS FOR UI =====

/**
 * Adds the new post to the submission list on the page.
 * @param {object} postData - The complete post data object.
 */
const addPostToUI = (postData) => {
    const { title, author, category, id } = postData;

    const listItem = document.createElement("li");
    listItem.setAttribute("id", id);
    // Set the content for the list item
    listItem.innerHTML = `<strong>Title:</strong> ${title} | <strong>Author:</strong> ${author} | <strong>Category:</strong> ${category}`;

    // Append the new list item to the <ul> with the id "submissionList"
    document.getElementById("submissionList").appendChild(listItem);
};

