document.addEventListener("DOMContentLoaded", () => {
    const toasts = document.querySelectorAll(".toast[data-dismiss-ms]");
    toasts.forEach((toast) => {
        const dismissMs = parseInt(toast.dataset.dismissMs, 10) || 3500;
        const hideToast = () => {
            if (toast.classList.contains("is-hiding")) return;
            toast.classList.add("is-hiding");
            setTimeout(() => toast.remove(), 260);
        };

        const timerId = setTimeout(hideToast, dismissMs);
        const closeBtn = toast.querySelector(".toast-close");
        if (closeBtn) {
            closeBtn.addEventListener("click", () => {
                clearTimeout(timerId);
                hideToast();
            });
        }
    });
});
