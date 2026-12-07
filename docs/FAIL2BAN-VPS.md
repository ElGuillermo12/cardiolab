# Fail2Ban per a CardioLab al VPS

La jail `traefik-cardiolab` compta els intents fallits d’accés a CardioLab a l’access log JSON de Traefik. El senyal és un **`POST /api/login` amb resposta `401`**, al domini configurat i al router `cardiolab@docker`. El filtre extreu la IP de `ClientHost` i l’hora de `StartUTC`. CardioLab també manté el seu límit d’intents a l’API.

Aquesta és una referència de la jail existent. Substitueix els marcadors pel domini amb els punts escapats, la ruta real de l’access log i, si escau, les adreces de confiança del teu entorn. Treu `<IP_DE_CONFIANÇA>` si vols conservar només les exclusions de loopback.

## Jail

Fitxer `/etc/fail2ban/jail.d/traefik-cardiolab.local`.

```ini
[traefik-cardiolab]
enabled = true
ignoreip = 127.0.0.1/8 ::1 <IP_DE_CONFIANÇA>
filter = traefik-cardiolab
logpath = /ruta/al/registre/de/traefik/access.log
maxretry = 5
findtime = 10m
bantime = 1h
bantime.increment = true
bantime.maxtime = 1w
action = traefik-docker-cardiolab
```

## Filtre

Fitxer `/etc/fail2ban/filter.d/traefik-cardiolab.conf`.

```ini
[Definition]
datepattern = "StartUTC"\s*:\s*"%%Y-%%m-%%dT%%H:%%M:%%S(?:\.\d{1,9})?%%z"
failregex = ^\s*(?=\{)(?=.*[{,]\s*"DownstreamStatus"\s*:\s*401\s*[,}])(?=.*[{,]\s*"RequestHost"\s*:\s*"<DOMINI_AMB_PUNTS_ESCAPATS>"\s*[,}])(?=.*[{,]\s*"RequestMethod"\s*:\s*"POST"\s*[,}])(?=.*[{,]\s*"RequestPath"\s*:\s*"/api/login(?:\?(?:[^"\\]|\\.)*)?"\s*[,}])(?=.*[{,]\s*"RouterName"\s*:\s*"cardiolab@docker"\s*[,}]).*?[{,]\s*"ClientHost"\s*:\s*"<HOST>"(?=\s*[,}]).*\}\s*$
ignoreregex =
```

Es compta la ruta exacta amb una consulta opcional. Els encerts d’accés i les respostes d’altres rutes, com la prova de Garmin, queden fora de la jail.

## Acció

Fitxer `/etc/fail2ban/action.d/traefik-docker-cardiolab.conf`.

```ini
[Definition]
actionstart = iptables -w -n -L DOCKER-USER >/dev/null &&
              (iptables -w -S f2b-traefik-cardiolab >/dev/null 2>&1 || iptables -w -N f2b-traefik-cardiolab) &&
              (iptables -w -C DOCKER-USER -p tcp -m multiport --dports 80,443 -j f2b-traefik-cardiolab 2>/dev/null ||
               iptables -w -I DOCKER-USER 1 -p tcp -m multiport --dports 80,443 -j f2b-traefik-cardiolab)
actionstop = iptables -w -D DOCKER-USER -p tcp -m multiport --dports 80,443 -j f2b-traefik-cardiolab
             iptables -w -F f2b-traefik-cardiolab
             iptables -w -X f2b-traefik-cardiolab
actioncheck = iptables -w -C DOCKER-USER -p tcp -m multiport --dports 80,443 -j f2b-traefik-cardiolab
actionban = iptables -w -I f2b-traefik-cardiolab 1 -s <ip> -j REJECT
actionunban = iptables -w -D f2b-traefik-cardiolab -s <ip> -j REJECT
```

Aquesta acció cobreix IPv4. El bloqueig s’aplica als ports 80 i 443 a `DOCKER-USER`. La mateixa IP també perd temporalment l’accés als altres serveis que comparteixen aquests ports. Cal que Traefik registri la IP real del client i continuï escrivint a la ruta configurada després de la rotació.

## Comprova la configuració existent

```sh
sudo fail2ban-client -t
sudo fail2ban-client status traefik-cardiolab
sudo fail2ban-regex --usedns=no /ruta/al/registre/de/traefik/access.log /etc/fail2ban/filter.d/traefik-cardiolab.conf
```

Per desbloquejar una adreça concreta, l’administrador pot executar `sudo fail2ban-client set traefik-cardiolab unbanip IP_DEL_CLIENT` amb l’adreça corresponent.
