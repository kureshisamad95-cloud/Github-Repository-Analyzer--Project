document.addEventListener("DOMContentLoaded", function () {
  var fields = document.getElementById("repository-fields");
  var addButton = document.getElementById("add-repository");

  if (fields && addButton) {
    addButton.addEventListener("click", function () {
      var currentFields = fields.querySelectorAll(".repository-field");
      if (currentFields.length >= 5) return;

      var number = currentFields.length + 1;
      var wrapper = document.createElement("div");
      wrapper.className = "col-md-6 repository-field";
      var label = document.createElement("label");
      label.className = "form-label";
      label.htmlFor = "repository-" + number;
      label.textContent = "Repository " + number;
      var input = document.createElement("input");
      input.className = "form-control";
      input.id = "repository-" + number;
      input.name = "repositories";
      input.placeholder = "owner/repository";
      wrapper.appendChild(label);
      wrapper.appendChild(input);
      fields.appendChild(wrapper);

      if (number === 5) addButton.disabled = true;
    });
  }
});
