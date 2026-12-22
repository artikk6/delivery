async function api(url, method = "GET", data = null) {
    const options = {
        method,
        headers: {"Content-Type": "application/json"}
    };

    if (data !== null) {
        options.body = JSON.stringify(data);
    }

    const response = await fetch(url, options);
    const result = await response.json();

    if (!response.ok) {
        throw new Error(result.error || "Произошла ошибка");
    }

    return result;
}

function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function showMessage(message) {
    const element = document.getElementById("message");
    element.textContent = message;
    element.classList.add("visible");

    setTimeout(() => {
        element.classList.remove("visible");
    }, 3000);
}

async function action(callback) {
    try {
        await callback();
    } catch (error) {
        showMessage(error.message);
    }
}

async function logout() {
    await api("/api/logout", "POST");
    window.location.href = "/login";
}

function showSection(id) {
    document.querySelectorAll(".section").forEach(section => {
        section.classList.add("hidden");
    });

    document.getElementById(id).classList.remove("hidden");

    if (id === "dashboard") loadStats();
    if (id === "orders") loadOrders();
    if (id === "clients") loadClients();
    if (id === "couriers") loadCouriers();
    if (id === "deliveries") loadDeliveries();
    if (id === "users") loadUsers();
}

async function loadStats() {
    await action(async () => {
        const data = await api("/api/stats");

        document.getElementById("totalOrders").textContent = data.total || 0;
        document.getElementById("newOrders").textContent = data.new_orders || 0;
        document.getElementById("assignedOrders").textContent = data.assigned_orders || 0;
        document.getElementById("inProgress").textContent = data.in_progress || 0;
        document.getElementById("delivered").textContent = data.delivered || 0;
        document.getElementById("cancelled").textContent = data.cancelled || 0;
    });
}

function openOrderForm() {
    document.getElementById("orderForm").classList.remove("hidden");
    loadClientOptions();
}

function closeOrderForm() {
    document.getElementById("orderForm").classList.add("hidden");
}

async function loadClientOptions() {
    const clients = await api("/api/clients");
    document.getElementById("orderClient").innerHTML = clients.map(client =>
        `<option value="${client.id}">${escapeHtml(client.c_full_name)} (${escapeHtml(client.c_phone)})</option>`
    ).join("");
}

async function createOrder() {
    await action(async () => {
        await api("/api/orders", "POST", {
            client_id: document.getElementById("orderClient").value,
            address: document.getElementById("orderAddress").value,
            delivery_price: document.getElementById("orderPrice").value,
            comment: document.getElementById("orderComment").value
        });

        closeOrderForm();
        document.getElementById("orderAddress").value = "";
        document.getElementById("orderPrice").value = "";
        document.getElementById("orderComment").value = "";

        showMessage("Заказ создан");
        loadOrders();
        loadStats();
    });
}

async function loadOrders() {
    await action(async () => {
        const search = document.getElementById("orderSearch").value;
        const status = document.getElementById("orderStatus").value;

        const params = new URLSearchParams({search, status});
        const orders = await api(`/api/orders?${params}`);

        document.getElementById("ordersTable").innerHTML = orders.map(order => `
            <tr>
                <td>#${order.id}</td>
                <td>${escapeHtml(order.client_name)}</td>
                <td>${escapeHtml(order.c_address)}</td>
                <td>${escapeHtml(order.courier_name || "Не назначен")}</td>
                <td>${order.c_delivery_price}</td>
                <td><span class="status">${escapeHtml(order.c_status)}</span></td>
                <td><button class="small" onclick="showOrder(${order.id})">Открыть</button></td>
            </tr>
        `).join("");
    });
}

async function showOrder(id) {
    await action(async () => {
        const order = await api(`/api/orders/${id}`);
        const couriers = await api("/api/couriers");

        const available = couriers.filter(courier =>
            courier.c_status === "свободен"
        );

        document.getElementById("modalContent").innerHTML = `
            <h2>Заказ №${order.id}</h2>

            <p><b>Клиент:</b> ${escapeHtml(order.client_name)}</p>
            <p><b>Телефон:</b> ${escapeHtml(order.client_phone)}</p>
            <p><b>Адрес:</b> ${escapeHtml(order.c_address)}</p>
            <p><b>Стоимость:</b> ${order.c_delivery_price}</p>
            <p><b>Дата:</b> ${escapeHtml(order.c_order_date)}</p>
            <p><b>Комментарий:</b> ${escapeHtml(order.c_comment || "Нет")}</p>
            <p><b>Курьер:</b> ${escapeHtml(order.courier_name || "Не назначен")}</p>
            <p><b>Статус:</b> ${escapeHtml(order.c_status)}</p>

            ${!["доставлен", "отменён"].includes(order.c_status) ? `
                <label>Назначить курьера</label>
                <select id="assignCourier">
                    ${available.map(courier => `
                        <option value="${courier.id}">
                            ${escapeHtml(courier.c_full_name)}
                        </option>
                    `).join("")}
                </select>

                <button onclick="assignCourier(${order.id})"
                    ${available.length === 0 ? "disabled" : ""}>
                    Назначить
                </button>

                <label>Изменить статус</label>
                <select id="newStatus">
                    ${["новый", "назначен курьер", "в пути", "доставлен", "отменён"]
                        .map(status => `<option ${status === order.c_status ? "selected" : ""}>${status}</option>`)
                        .join("")}
                </select>

                <button onclick="changeStatus(${order.id})">Сохранить статус</button>

                <button class="secondary" onclick="editOrder(${order.id})">
                    Редактировать
                </button>
            ` : ""}
        `;

        document.getElementById("modal").classList.remove("hidden");
    });
}

function closeModal() {
    document.getElementById("modal").classList.add("hidden");
}

async function assignCourier(orderId) {
    await action(async () => {
        const courierId = document.getElementById("assignCourier").value;

        if (!courierId) {
            throw new Error("Нет доступных курьеров");
        }

        await api(`/api/orders/${orderId}/assign`, "POST", {
            courier_id: courierId
        });

        closeModal();
        showMessage("Курьер назначен");
        loadOrders();
        loadCouriers();
        loadStats();
    });
}

async function changeStatus(orderId) {
    await action(async () => {
        const status = document.getElementById("newStatus").value;

        await api(`/api/orders/${orderId}/status`, "PUT", {status});

        closeModal();
        showMessage("Статус изменён");
        loadOrders();
        loadCouriers();
        loadDeliveries();
        loadStats();
    });
}

async function editOrder(id) {
    await action(async () => {
        const order = await api(`/api/orders/${id}`);
        const clients = await api("/api/clients");

        document.getElementById("modalContent").innerHTML = `
            <h2>Редактирование заказа №${id}</h2>

            <label>Клиент</label>
            <select id="editOrderClient">
                ${clients.map(client => `
                    <option value="${client.id}" ${client.id === order.c_client_id ? "selected" : ""}>
                        ${escapeHtml(client.c_full_name)}
                    </option>
                `).join("")}
            </select>

            <label>Адрес</label>
            <input id="editOrderAddress" value="${escapeHtml(order.c_address)}">

            <label>Стоимость</label>
            <input id="editOrderPrice" type="number" min="0" step="0.01"
                value="${order.c_delivery_price}">

            <label>Комментарий</label>
            <textarea id="editOrderComment">${escapeHtml(order.c_comment || "")}</textarea>

            <button onclick="saveOrder(${id})">Сохранить</button>
        `;
    });
}

async function saveOrder(id) {
    await action(async () => {
        await api(`/api/orders/${id}`, "PUT", {
            client_id: document.getElementById("editOrderClient").value,
            address: document.getElementById("editOrderAddress").value,
            delivery_price: document.getElementById("editOrderPrice").value,
            comment: document.getElementById("editOrderComment").value
        });

        closeModal();
        loadOrders();
        showMessage("Заказ обновлён");
    });
}

function openClientForm() {
    document.getElementById("clientForm").classList.remove("hidden");
    document.getElementById("clientFormTitle").textContent = "Новый клиент";
    document.getElementById("clientId").value = "";
    document.getElementById("clientName").value = "";
    document.getElementById("clientPhone").value = "";
    document.getElementById("clientEmail").value = "";
}

function closeClientForm() {
    document.getElementById("clientForm").classList.add("hidden");
}

async function loadClients() {
    await action(async () => {
        const search = document.getElementById("clientSearch").value;
        const clients = await api(`/api/clients?search=${encodeURIComponent(search)}`);

        document.getElementById("clientsTable").innerHTML = clients.map(client => `
            <tr>
                <td>${client.id}</td>
                <td>${escapeHtml(client.c_full_name)}</td>
                <td>${escapeHtml(client.c_phone)}</td>
                <td>${escapeHtml(client.c_email || "")}</td>
                <td><button class="small" onclick="editClient(${client.id})">Изменить</button></td>
            </tr>
        `).join("");
    });
}

async function editClient(id) {
    await action(async () => {
        const clients = await api("/api/clients");
        const client = clients.find(item => item.id === id);

        document.getElementById("clientForm").classList.remove("hidden");
        document.getElementById("clientFormTitle").textContent = "Изменить клиента";
        document.getElementById("clientId").value = client.id;
        document.getElementById("clientName").value = client.c_full_name;
        document.getElementById("clientPhone").value = client.c_phone;
        document.getElementById("clientEmail").value = client.c_email || "";
    });
}

async function saveClient() {
    await action(async () => {
        const id = document.getElementById("clientId").value;

        const data = {
            full_name: document.getElementById("clientName").value,
            phone: document.getElementById("clientPhone").value,
            email: document.getElementById("clientEmail").value
        };

        if (id) {
            await api(`/api/clients/${id}`, "PUT", data);
        } else {
            await api("/api/clients", "POST", data);
        }

        closeClientForm();
        loadClients();
        showMessage("Данные клиента сохранены");
    });
}

function openCourierForm() {
    document.getElementById("courierForm").classList.remove("hidden");
    document.getElementById("courierFormTitle").textContent = "Новый курьер";
    document.getElementById("courierId").value = "";
    document.getElementById("courierName").value = "";
    document.getElementById("courierPhone").value = "";
    document.getElementById("courierStatus").value = "свободен";
}

function closeCourierForm() {
    document.getElementById("courierForm").classList.add("hidden");
}

async function loadCouriers() {
    await action(async () => {
        const couriers = await api("/api/couriers");

        document.getElementById("couriersTable").innerHTML = couriers.map(courier => `
            <tr>
                <td>${courier.id}</td>
                <td>${escapeHtml(courier.c_full_name)}</td>
                <td>${escapeHtml(courier.c_phone)}</td>
                <td><span class="status">${escapeHtml(courier.c_status)}</span></td>
                <td><button class="small" onclick="editCourier(${courier.id})">Изменить</button></td>
            </tr>
        `).join("");

        document.getElementById("deliveryCourier").innerHTML =
            '<option value="">Все курьеры</option>' +
            couriers.map(courier => `
                <option value="${courier.id}">${escapeHtml(courier.c_full_name)}</option>
            `).join("");
    });
}

async function editCourier(id) {
    await action(async () => {
        const couriers = await api("/api/couriers");
        const courier = couriers.find(item => item.id === id);

        document.getElementById("courierForm").classList.remove("hidden");
        document.getElementById("courierFormTitle").textContent = "Изменить курьера";
        document.getElementById("courierId").value = courier.id;
        document.getElementById("courierName").value = courier.c_full_name;
        document.getElementById("courierPhone").value = courier.c_phone;
        document.getElementById("courierStatus").innerHTML = `
            <option ${courier.c_status === "свободен" ? "selected" : ""}>свободен</option>
            <option ${courier.c_status === "занят" ? "selected" : ""}>занят</option>
            <option ${courier.c_status === "не работает" ? "selected" : ""}>не работает</option>
        `;
    });
}

async function saveCourier() {
    await action(async () => {
        const id = document.getElementById("courierId").value;

        const data = {
            full_name: document.getElementById("courierName").value,
            phone: document.getElementById("courierPhone").value,
            status: document.getElementById("courierStatus").value
        };

        if (id) {
            await api(`/api/couriers/${id}`, "PUT", data);
        } else {
            await api("/api/couriers", "POST", data);
        }

        closeCourierForm();
        loadCouriers();
        showMessage("Данные курьера сохранены");
    });
}

async function loadDeliveries() {
    await action(async () => {
        const courier = document.getElementById("deliveryCourier").value;
        const status = document.getElementById("deliveryStatus").value;

        const params = new URLSearchParams({
            courier_id: courier,
            status: status
        });

        const deliveries = await api(`/api/deliveries?${params}`);

        document.getElementById("deliveriesTable").innerHTML = deliveries.map(item => `
            <tr>
                <td>#${item.id}</td>
                <td>${escapeHtml(item.client_name)}</td>
                <td>${escapeHtml(item.c_address)}</td>
                <td>${escapeHtml(item.courier_name || "Не назначен")}</td>
                <td>${escapeHtml(item.c_order_date)}</td>
                <td><span class="status">${escapeHtml(item.c_status)}</span></td>
            </tr>
        `).join("");
    });
}

function openUserForm() {
    document.getElementById("userForm").classList.remove("hidden");
}

function closeUserForm() {
    document.getElementById("userForm").classList.add("hidden");
}

async function createUser() {
    await action(async () => {
        await api("/api/users", "POST", {
            username: document.getElementById("userLogin").value,
            password: document.getElementById("userPassword").value,
            role: document.getElementById("userRole").value
        });

        closeUserForm();
        loadUsers();
        showMessage("Пользователь создан");
    });
}

async function loadUsers() {
    await action(async () => {
        const users = await api("/api/users");

        document.getElementById("usersTable").innerHTML = users.map(user => `
            <tr>
                <td>${user.id}</td>
                <td>${escapeHtml(user.c_username)}</td>
                <td>${user.c_role === "admin" ? "Администратор" : "Сотрудник"}</td>
                <td><button class="small danger" onclick="deleteUser(${user.id})">Удалить</button></td>
            </tr>
        `).join("");
    });
}

async function deleteUser(id) {
    if (!confirm("Удалить пользователя?")) return;

    await action(async () => {
        await api(`/api/users/${id}`, "DELETE");
        loadUsers();
        showMessage("Пользователь удалён");
    });
}

document.addEventListener("DOMContentLoaded", () => {
    loadStats();
});
