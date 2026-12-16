(function () {
  document.querySelectorAll("[data-dialog-open]").forEach(function (button) {
    button.addEventListener("click", function () {
      var target = document.getElementById(button.dataset.dialogOpen);
      if (button.dataset.dialogAction) {
        target.querySelector("form").action = button.dataset.dialogAction;
        target.querySelector("[data-dialog-label]").textContent = button.dataset.dialogName;
      }
      target.showModal();
    });
  });

  document.querySelectorAll(".user-dialog").forEach(function (dialog) {
    dialog.querySelector("[data-dialog-close]").addEventListener("click", function () {
      dialog.close();
    });
    dialog.addEventListener("close", function () {
      var password = dialog.querySelector("input[type=password]");
      if (password) password.value = "";
    });
  });

  var newToken = document.getElementById("new-token-dialog");
  if (newToken) {
    var tokenField = newToken.querySelector("input");
    newToken.removeAttribute("open");
    newToken.showModal();
    newToken.addEventListener("cancel", function (event) {
      event.preventDefault();
    });
    newToken.addEventListener("close", function () {
      newToken.remove();
    });
    newToken.querySelector("[data-token-copy]").addEventListener("click", function (event) {
      tokenField.select();
      if (document.execCommand("copy")) {
        event.currentTarget.querySelector("span").textContent = "Copiado";
      }
    });
  }

  var form = document.getElementById("user-edit-form");
  if (!form) return;

  var dialog = document.getElementById("confirm-password-dialog");
  var dialogPassword = dialog.querySelector("input[type=password]");
  var email = document.getElementById("field-email");

  form.addEventListener("submit", function (event) {
    var needsPassword =
      form.dataset.confirmPassword === "always" || email.value.trim() !== email.dataset.savedEmail;
    if (!needsPassword) return;
    if (dialog.open && dialogPassword.value) return;
    event.preventDefault();
    if (!dialog.open) dialog.showModal();
    dialogPassword.focus();
  });

  var photo = form.querySelector("[data-user-photo]");
  var image = photo.querySelector(".user-avatar img");
  var file = document.getElementById("field-image-upload");
  var url = document.getElementById("field-image-url");
  var link = photo.querySelector("[data-photo-link]");
  var clear = photo.querySelector("[data-photo-clear]");
  var status = photo.querySelector("[data-photo-status]");
  var message = photo.querySelector("[data-photo-message]");
  var savedImage = image && image.src;
  var savedUrl = url.value;

  function preview(src) {
    if (image) image.src = src;
  }

  function reset() {
    link.hidden = true;
    url.required = false;
    url.value = savedUrl;
    clear.disabled = true;
    status.hidden = true;
    preview(savedImage);
  }

  function notify(text) {
    message.textContent = text;
    status.hidden = false;
  }

  var actions = {
    upload: function () {
      file.click();
    },
    link: function () {
      file.value = "";
      reset();
      link.hidden = false;
      url.required = true;
      url.value = /^https?:/.test(savedUrl) ? savedUrl : "";
      clear.disabled = false;
      notify("A foto muda quando você salvar as alterações.");
      url.focus();
    },
    remove: function () {
      file.value = "";
      reset();
      url.value = "";
      clear.disabled = false;
      if (image) image.src = "/base/images/placeholder-user.png";
      notify("A foto será removida quando você salvar as alterações.");
    },
    undo: function () {
      file.value = "";
      reset();
    },
  };

  photo.querySelectorAll("[data-photo-action]").forEach(function (button) {
    button.addEventListener("click", function () {
      actions[button.dataset.photoAction]();
    });
  });

  file.addEventListener("change", function () {
    if (!file.files.length) return;
    reset();
    preview(URL.createObjectURL(file.files[0]));
    notify("A nova foto vale quando você salvar as alterações.");
  });

  url.addEventListener("change", function () {
    if (/^https?:/.test(url.value)) preview(url.value);
  });
})();
