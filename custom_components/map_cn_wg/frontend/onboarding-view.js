(function () {
  if (!location.pathname.includes("onboarding")) return;

  const LATITUDE = __LATITUDE__;
  const LONGITUDE = __LONGITUDE__;
  const ZOOM = __ZOOM__;
  const FALLBACK = { latitude: LATITUDE, longitude: LONGITUDE };

  const COMPONENT_ZOOM = ZOOM + 1;

  const findDescriptor = (ctor, key) => {
    for (let proto = ctor.prototype; proto; proto = Object.getPrototypeOf(proto)) {
      const descriptor = Object.getOwnPropertyDescriptor(proto, key);
      if (descriptor) return descriptor;
    }
    return null;
  };

  const HA_DEFAULT = { latitude: 52.3731339, longitude: 4.8903147 };
  const isUnset = (value) =>
    value.latitude == null ||
    value.longitude == null ||
    (Math.abs(value.latitude) < 1e-6 && Math.abs(value.longitude) < 1e-6) ||
    (Math.abs(value.latitude - HA_DEFAULT.latitude) < 1e-4 &&
      Math.abs(value.longitude - HA_DEFAULT.longitude) < 1e-4);

  const patchConfig = (ctor) => {
    const base = findDescriptor(ctor, "_config");
    if (!base || base.__mapCn) return;
    const descriptor = {
      ...base,
      get() {
        const value = base.get ? base.get.call(this) : this.__mapCnConfig;
        if (value == null) return FALLBACK;
        if (!isUnset(value)) return value;
        if (this.__mapCnSource !== value) {
          this.__mapCnSource = value;
          this.__mapCnView = { ...value, latitude: LATITUDE, longitude: LONGITUDE };
        }
        return this.__mapCnView;
      },
      set(value) {
        if (base.set) base.set.call(this, value);
        else this.__mapCnConfig = value;
      },
    };
    descriptor.__mapCn = true;
    Object.defineProperty(ctor.prototype, "_config", descriptor);
  };

  const centerOnce = (el) => {
    if (el.__mapCnCentered) return;
    const map = el._engine && el._engine._map;
    if (!map || typeof map.jumpTo !== "function") return;
    el.__mapCnCentered = true;
    try {
      map.jumpTo({ center: [LONGITUDE, LATITUDE], zoom: ZOOM });
    } catch (err) {

      el.__mapCnCentered = false;
    }
  };

  const centerWhenReady = (el) => {
    if (el.__mapCnWatch) return;
    el.__mapCnWatch = true;
    let tries = 0;
    const tick = () => {
      centerOnce(el);
      if (!el.__mapCnCentered && tries++ < 50) setTimeout(tick, 100);
    };
    setTimeout(tick, 100);
  };

  const prepare = (el) => {
    if (!el || el.tagName !== "HA-MAP") return;

    patchConfig(el.constructor);
    el.zoom = COMPONENT_ZOOM;
    centerWhenReady(el);
  };

  const originalDefine = customElements.define.bind(customElements);
  customElements.define = function (name, ctor, options) {
    const result = originalDefine(name, ctor, options);
    if (name === "ha-map") patchConfig(ctor);
    return result;
  };
  const existing = customElements.get("ha-map");
  if (existing) patchConfig(existing);

  const originalAttachShadow = Element.prototype.attachShadow;
  Element.prototype.attachShadow = function (init) {
    const root = originalAttachShadow.call(this, init);
    prepare(this);
    return root;
  };

  document.querySelectorAll("ha-map").forEach(prepare);
})();
