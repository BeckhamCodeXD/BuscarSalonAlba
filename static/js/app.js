document.addEventListener("DOMContentLoaded", () => {
    // =====================================================================
    // ELEMENTOS BUSCADOR PÚBLICO
    // =====================================================================
    const appWrapper = document.getElementById("appWrapper");
    const vistaPublica = document.getElementById("vistaPublica");
    const vistaAdmin = document.getElementById("vistaAdmin");

    const form = document.getElementById("formBusqueda");
    const input = document.getElementById("inputQuery");
    const btnClear = document.getElementById("btnClear");
    const btnBuscar = document.getElementById("btnBuscar");
    const contenedor = document.getElementById("resultados");

    let resultadosActuales = [];
    let filtroSedeActivo = "TODAS";

    const escapeHTML = (str) => {
        if (str === null || str === undefined) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    };

    const actualizarBotonLimpiar = () => {
        const soloDigitos = input.value.replace(/\D/g, "").slice(0, 8);
        if (input.value !== soloDigitos) {
            input.value = soloDigitos;
        }
        if (input.value.length > 0) {
            btnClear.classList.add("visible");
        } else {
            btnClear.classList.remove("visible");
        }
    };

    input.addEventListener("input", actualizarBotonLimpiar);

    btnClear.addEventListener("click", () => {
        input.value = "";
        actualizarBotonLimpiar();
        contenedor.classList.add("hidden");
        contenedor.innerHTML = "";
        resultadosActuales = [];
        filtroSedeActivo = "TODAS";
        input.focus();
    });

    const renderizarResultados = () => {
        const filtrados = filtroSedeActivo === "TODAS"
            ? resultadosActuales
            : resultadosActuales.filter(item => (item.Sede || "").toLowerCase() === filtroSedeActivo.toLowerCase());

        const sedesUnicas = [...new Set(resultadosActuales.map(a => a.Sede).filter(Boolean))];

        let barraFiltroHTML = "";
        if (resultadosActuales.length > 1) {
            const pills = ["TODAS", ...sedesUnicas].map(sede => {
                const etiqueta = sede === "TODAS" ? `Todas (${resultadosActuales.length})` : sede;
                const activeClass = filtroSedeActivo.toLowerCase() === sede.toLowerCase() ? "active" : "";
                return `<button type="button" class="sede-pill ${activeClass}" data-sede="${escapeHTML(sede)}">${escapeHTML(etiqueta)}</button>`;
            }).join("");

            barraFiltroHTML = `
                <div class="sede-filter-bar">
                    <span class="results-counter">Mostrando ${filtrados.length} de ${resultadosActuales.length} coincidencia(s)</span>
                    <div class="sede-pills">${pills}</div>
                </div>
            `;
        }

        const tarjetasHTML = filtrados.map((a, idx) => {
            const nombre = escapeHTML(a.ApellidosNombres ?? a.apellidos_nombres ?? a.nombre ?? "Sin nombre");
            const dni = escapeHTML(a.DNI ?? a.dni ?? "-");
            const bio = escapeHTML(a.CodigoBiometrico ?? a.codigo_biometrico ?? "-");
            const salon = escapeHTML(a.Salon ?? a.salon ?? "-");
            const sede = escapeHTML(a.Sede ?? a.sede ?? "-");

            return `
                <article class="student-card" style="animation-delay: ${idx * 0.04}s">
                    <div class="student-header">
                        <div>
                            <span class="student-tag">
                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">
                                    <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
                                    <circle cx="12" cy="7" r="4"></circle>
                                </svg>
                                Alumno Matriculado
                            </span>
                            <h2 class="student-name">${nombre}</h2>
                            <div class="student-meta">
                                <span class="meta-chip">DNI: <strong>${dni}</strong></span>
                                <span class="meta-chip">&bull;</span>
                                <span class="meta-chip">Cód. Biométrico: <strong>${bio || "-"}</strong></span>
                            </div>
                        </div>
                    </div>

                    <div class="assignment-box">
                        <div class="assignment-item">
                            <span class="assignment-label">Salón Asignado</span>
                            <span class="salon-value">${salon}</span>
                        </div>
                        <div class="assignment-item sede-col">
                            <span class="assignment-label">Sede</span>
                            <span class="sede-badge">
                                <span class="sede-dot"></span>
                                ${sede}
                            </span>
                        </div>
                    </div>
                </article>
            `;
        }).join("");

        contenedor.innerHTML = barraFiltroHTML + tarjetasHTML;

        contenedor.querySelectorAll(".sede-pill").forEach(btn => {
            btn.addEventListener("click", () => {
                filtroSedeActivo = btn.getAttribute("data-sede");
                renderizarResultados();
            });
        });
    };

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const q = input.value.replace(/\D/g, "").trim();
        if (q.length !== 8) {
            contenedor.classList.remove("hidden");
            contenedor.innerHTML = `
                <div class="alert-box alert-warning">
                    <span>Por favor, ingresa un número de DNI válido de 8 dígitos.</span>
                </div>
            `;
            input.focus();
            return;
        }

        filtroSedeActivo = "TODAS";
        btnBuscar.disabled = true;
        contenedor.classList.remove("hidden");
        contenedor.innerHTML = `
            <div class="loading-box">
                <div class="spinner"></div>
                <span>Consultando base de datos ALBA...</span>
            </div>
        `;

        try {
            const res = await fetch(`/api/buscar?q=${encodeURIComponent(q)}`);
            const data = await res.json();

            if (data.encontrado && Array.isArray(data.datos) && data.datos.length > 0) {
                resultadosActuales = data.datos;
                renderizarResultados();
            } else {
                resultadosActuales = [];
                contenedor.innerHTML = `
                    <div class="alert-box alert-warning">
                        <span>${escapeHTML(data.mensaje || "No se encontraron resultados.")}</span>
                    </div>
                `;
            }
        } catch (err) {
            resultadosActuales = [];
            contenedor.innerHTML = `
                <div class="alert-box alert-error">
                    <span>Error de conexión con el servidor.</span>
                </div>
            `;
        } finally {
            btnBuscar.disabled = false;
            input.select();
        }
    });

    // =====================================================================
    // MODO ADMINISTRADOR Y CRUD POR SEDE
    // =====================================================================
    const btnAbrirAdmin = document.getElementById("btnAbrirAdmin");
    const modalLogin = document.getElementById("modalLogin");
    const formAdminLogin = document.getElementById("formAdminLogin");
    const loginErrorMsg = document.getElementById("loginErrorMsg");

    const adminSedeBadge = document.getElementById("adminSedeBadge");
    const adminUserLabel = document.getElementById("adminUserLabel");
    const adminTableSubtitle = document.getElementById("adminTableSubtitle");
    const adminAlert = document.getElementById("adminAlert");
    const adminTablaBody = document.getElementById("adminTablaBody");
    const adminTotalRegistros = document.getElementById("adminTotalRegistros");
    const adminFiltroInput = document.getElementById("adminFiltroInput");

    const btnEliminarSeleccionado = document.getElementById("btnEliminarSeleccionado");
    const btnEliminarTodos = document.getElementById("btnEliminarTodos");

    const boxSubirExcel = document.getElementById("boxSubirExcel");
    const formSubirExcel = document.getElementById("formSubirExcel");

    const modalAlumno = document.getElementById("modalAlumno");
    const formAlumnoCRUD = document.getElementById("formAlumnoCRUD");

    let alumnosAdmin = [];
    let dniSeleccionado = null;

    const mostrarAlertaAdmin = (mensaje, tipo = "success") => {
        adminAlert.textContent = mensaje;
        adminAlert.className = `alert-box alert-${tipo}`;
        adminAlert.classList.remove("hidden");
        setTimeout(() => {
            adminAlert.classList.add("hidden");
        }, 5000);
    };

    const mostrarVistaAdmin = (info) => {
        vistaPublica.classList.add("hidden");
        vistaAdmin.classList.remove("hidden");
        appWrapper.classList.add("admin-wide");
        adminSedeBadge.textContent = info.sede;
        adminUserLabel.textContent = info.usuario;
        adminTableSubtitle.textContent = `Base de datos asignada: ${info.tabla} (Acceso exclusivo a ${info.sede})`;
        cargarAlumnosAdmin();
    };

    const mostrarVistaPublica = () => {
        vistaAdmin.classList.add("hidden");
        vistaPublica.classList.remove("hidden");
        appWrapper.classList.remove("admin-wide");
        dniSeleccionado = null;
        btnEliminarSeleccionado.disabled = true;
    };

    // Verificar si ya hay una sesión de administrador activa al cargar la página
    fetch("/api/admin/status")
        .then(r => r.json())
        .then(data => {
            if (data.autenticado) {
                btnAbrirAdmin.innerHTML = `<span>Panel ${escapeHTML(data.sede)}</span>`;
            }
        })
        .catch(() => {});

    btnAbrirAdmin.addEventListener("click", async () => {
        const res = await fetch("/api/admin/status");
        const data = await res.json();
        if (data.autenticado) {
            mostrarVistaAdmin(data);
        } else {
            loginErrorMsg.classList.add("hidden");
            formAdminLogin.reset();
            modalLogin.classList.remove("hidden");
            document.getElementById("loginUsuario").focus();
        }
    });

    document.getElementById("btnCerrarModalLogin").addEventListener("click", () => modalLogin.classList.add("hidden"));
    document.getElementById("btnCancelarLogin").addEventListener("click", () => modalLogin.classList.add("hidden"));

    formAdminLogin.addEventListener("submit", async (e) => {
        e.preventDefault();
        const usuario = document.getElementById("loginUsuario").value.trim();
        const clave = document.getElementById("loginClave").value.trim();

        const res = await fetch("/api/admin/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ usuario, clave })
        });
        const data = await res.json();

        if (data.ok) {
            modalLogin.classList.add("hidden");
            btnAbrirAdmin.innerHTML = `<span>Panel ${escapeHTML(data.sede)}</span>`;
            mostrarVistaAdmin(data);
        } else {
            loginErrorMsg.textContent = data.mensaje;
            loginErrorMsg.classList.remove("hidden");
        }
    });

    document.getElementById("btnVolverBuscador").addEventListener("click", mostrarVistaPublica);

    document.getElementById("btnCerrarSesion").addEventListener("click", async () => {
        await fetch("/api/admin/logout", { method: "POST" });
        btnAbrirAdmin.innerHTML = `<span>Modo Admin</span>`;
        mostrarVistaPublica();
    });

    const renderizarTablaAdmin = () => {
        adminTotalRegistros.textContent = `${alumnosAdmin.length} alumno(s)`;

        if (!alumnosAdmin.length) {
            adminTablaBody.innerHTML = `
                <tr>
                    <td colspan="6" class="empty-cell">No hay alumnos registrados en esta sede.</td>
                </tr>
            `;
            dniSeleccionado = null;
            btnEliminarSeleccionado.disabled = true;
            return;
        }

        adminTablaBody.innerHTML = alumnosAdmin.map(al => {
            const dni = escapeHTML(al.DNI);
            const bio = escapeHTML(al.CodigoBiometrico || "-");
            const nombres = escapeHTML(al.ApellidosNombres);
            const salon = escapeHTML(al.Salon);
            const isSelected = dniSeleccionado === al.DNI;

            return `
                <tr data-dni="${dni}" class="${isSelected ? "row-selected" : ""}">
                    <td style="text-align: center;">
                        <input type="radio" name="selAlumno" value="${dni}" ${isSelected ? "checked" : ""}>
                    </td>
                    <td><strong>${bio}</strong></td>
                    <td>${dni}</td>
                    <td>${nombres}</td>
                    <td><span class="salon-pill-table">${salon}</span></td>
                    <td style="text-align: right;">
                        <button type="button" class="btn-row-edit" data-edit-dni="${dni}">Editar</button>
                    </td>
                </tr>
            `;
        }).join("");

        // Selección de fila para el botón "Eliminar Seleccionado"
        adminTablaBody.querySelectorAll("tr[data-dni]").forEach(row => {
            row.addEventListener("click", (e) => {
                if (e.target.closest(".btn-row-edit")) return;
                dniSeleccionado = row.getAttribute("data-dni");
                btnEliminarSeleccionado.disabled = false;
                renderizarTablaAdmin();
            });
        });

        // Botón Editar por fila
        adminTablaBody.querySelectorAll(".btn-row-edit").forEach(btn => {
            btn.addEventListener("click", (e) => {
                e.stopPropagation();
                const dniTarget = btn.getAttribute("data-edit-dni");
                const alumno = alumnosAdmin.find(x => x.DNI === dniTarget);
                if (!alumno) return;

                document.getElementById("modalAlumnoTitulo").textContent = "Editar Alumno";
                document.getElementById("alumnoDniOriginal").value = alumno.DNI;
                document.getElementById("alumnoCodigoBio").value = alumno.CodigoBiometrico || "";
                document.getElementById("alumnoDni").value = alumno.DNI;
                document.getElementById("alumnoNombres").value = alumno.ApellidosNombres;
                document.getElementById("alumnoSalon").value = alumno.Salon;
                modalAlumno.classList.remove("hidden");
            });
        });
    };

    const cargarAlumnosAdmin = async (filtro = "") => {
        adminTablaBody.innerHTML = `<tr><td colspan="6" class="empty-cell">Cargando datos...</td></tr>`;
        const res = await fetch(`/api/admin/alumnos?filtro=${encodeURIComponent(filtro)}`);
        if (res.status === 401) {
            mostrarVistaPublica();
            return;
        }
        const data = await res.json();
        if (data.ok) {
            alumnosAdmin = data.datos;
            if (dniSeleccionado && !alumnosAdmin.some(a => a.DNI === dniSeleccionado)) {
                dniSeleccionado = null;
                btnEliminarSeleccionado.disabled = true;
            }
            renderizarTablaAdmin();
        } else {
            mostrarAlertaAdmin(data.mensaje || "Error al cargar alumnos", "error");
        }
    };

    let timerFiltro = null;
    adminFiltroInput.addEventListener("input", () => {
        clearTimeout(timerFiltro);
        timerFiltro = setTimeout(() => {
            cargarAlumnosAdmin(adminFiltroInput.value.trim());
        }, 250);
    });

    // Modal Nuevo Alumno
    document.getElementById("btnNuevoAlumno").addEventListener("click", () => {
        document.getElementById("modalAlumnoTitulo").textContent = "Registrar Nuevo Alumno";
        document.getElementById("alumnoDniOriginal").value = "";
        formAlumnoCRUD.reset();
        modalAlumno.classList.remove("hidden");
        document.getElementById("alumnoCodigoBio").focus();
    });

    document.getElementById("btnCerrarModalAlumno").addEventListener("click", () => modalAlumno.classList.add("hidden"));
    document.getElementById("btnCancelarAlumno").addEventListener("click", () => modalAlumno.classList.add("hidden"));

    formAlumnoCRUD.addEventListener("submit", async (e) => {
        e.preventDefault();
        const dniOriginal = document.getElementById("alumnoDniOriginal").value.trim();
        const payload = {
            CodigoBiometrico: document.getElementById("alumnoCodigoBio").value.trim(),
            DNI: document.getElementById("alumnoDni").value.replace(/\D/g, "").trim(),
            ApellidosNombres: document.getElementById("alumnoNombres").value.trim(),
            Salon: document.getElementById("alumnoSalon").value.trim()
        };

        const url = dniOriginal
            ? `/api/admin/alumnos/${encodeURIComponent(dniOriginal)}`
            : "/api/admin/alumnos";
        const method = dniOriginal ? "PUT" : "POST";

        const res = await fetch(url, {
            method,
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();

        if (data.ok) {
            modalAlumno.classList.add("hidden");
            mostrarAlertaAdmin(data.mensaje, "success");
            cargarAlumnosAdmin(adminFiltroInput.value.trim());
        } else {
            alert(data.mensaje || "No se pudo guardar el registro.");
        }
    });

    // Botón 1: Eliminar un solo alumno seleccionado
    btnEliminarSeleccionado.addEventListener("click", async () => {
        if (!dniSeleccionado) return;
        const alumno = alumnosAdmin.find(a => a.DNI === dniSeleccionado);
        const nombreTexto = alumno ? `${alumno.ApellidosNombres} (DNI: ${dniSeleccionado})` : dniSeleccionado;

        if (!confirm(`¿Seguro que deseas eliminar al alumno seleccionado?\n\n${nombreTexto}`)) {
            return;
        }

        const res = await fetch(`/api/admin/alumnos/${encodeURIComponent(dniSeleccionado)}`, {
            method: "DELETE"
        });
        const data = await res.json();

        if (data.ok) {
            dniSeleccionado = null;
            btnEliminarSeleccionado.disabled = true;
            mostrarAlertaAdmin(data.mensaje, "success");
            cargarAlumnosAdmin(adminFiltroInput.value.trim());
        } else {
            mostrarAlertaAdmin(data.mensaje || "Error al eliminar el alumno.", "error");
        }
    });

    // Botón 2: Eliminación total de alumnos de la tabla de la sede actual
    btnEliminarTodos.addEventListener("click", async () => {
        const sedeActual = adminSedeBadge.textContent;
        const confirmacion = prompt(
            `ADVERTENCIA: Se eliminarán TODOS los alumnos de ${sedeActual}.\n\nEscribe ELIMINAR para confirmar:`
        );

        if (confirmacion !== "ELIMINAR") {
            return;
        }

        const res = await fetch("/api/admin/alumnos/eliminar-todos", {
            method: "DELETE"
        });
        const data = await res.json();

        if (data.ok) {
            dniSeleccionado = null;
            btnEliminarSeleccionado.disabled = true;
            mostrarAlertaAdmin(data.mensaje, "success");
            cargarAlumnosAdmin();
        } else {
            mostrarAlertaAdmin(data.mensaje || "Error en la eliminación total.", "error");
        }
    });

    // Subir archivo Excel (.xlsx)
    document.getElementById("btnAbrirExcel").addEventListener("click", () => {
        boxSubirExcel.classList.toggle("hidden");
    });

    document.getElementById("btnCerrarExcel").addEventListener("click", () => {
        boxSubirExcel.classList.add("hidden");
    });

    formSubirExcel.addEventListener("submit", async (e) => {
        e.preventDefault();
        const fileInput = document.getElementById("inputArchivoExcel");
        if (!fileInput.files.length) return;

        const btnProcesar = document.getElementById("btnProcesarExcel");
        btnProcesar.disabled = true;
        btnProcesar.textContent = "Importando...";

        const formData = new FormData();
        formData.append("archivo", fileInput.files[0]);

        try {
            const res = await fetch("/api/admin/subir-excel", {
                method: "POST",
                body: formData
            });
            const data = await res.json();

            if (data.ok) {
                formSubirExcel.reset();
                boxSubirExcel.classList.add("hidden");
                mostrarAlertaAdmin(data.mensaje, "success");
                cargarAlumnosAdmin(adminFiltroInput.value.trim());
            } else {
                mostrarAlertaAdmin(data.mensaje || "Error al importar el Excel.", "error");
            }
        } catch (err) {
            mostrarAlertaAdmin("Error de red al subir el archivo Excel.", "error");
        } finally {
            btnProcesar.disabled = false;
            btnProcesar.textContent = "Cargar y Guardar Alumnos";
        }
    });
});
