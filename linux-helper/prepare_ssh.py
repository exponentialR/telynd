#!/usr/bin/python3 -I
"""Fixed, package-owned administrator action. Takes no caller-supplied input."""
import os
from pathlib import Path
import subprocess
import sys


class PreparationError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def prepare(run=subprocess.run, exists=lambda name: Path(name).is_file()):
    def step(code, message, args, timeout):
        try:
            run(args, check=True, timeout=timeout)
        except (subprocess.SubprocessError, OSError) as error:
            raise PreparationError(code, message) from error

    # Do not change authentication settings, keys, firewall rules or VPNs.
    if not exists('/usr/sbin/sshd'):
        step(10, 'Could not install OpenSSH Server.',
             ['/usr/bin/apt-get', '-y', '-o', 'Dpkg::Options::=--force-confold', 'install', 'openssh-server'], 300)
    # systemd creates sshd's runtime directory and runs the packaged preflight.
    step(11, 'Could not start the OpenSSH service.', ['/usr/bin/systemctl', 'start', 'ssh.service'], 30)
    step(12, 'The OpenSSH configuration check failed.', ['/usr/sbin/sshd', '-t'], 10)
    step(13, 'Could not enable OpenSSH at startup.', ['/usr/bin/systemctl', 'enable', 'ssh.service'], 30)
    # Ubuntu may retain a listening socket while its on-demand service is idle.
    try:
        run(['/usr/bin/systemctl', 'is-active', '--quiet', 'ssh.service'], check=True, timeout=10)
    except subprocess.CalledProcessError:
        step(14, 'Neither the OpenSSH service nor its socket is active.',
             ['/usr/bin/systemctl', 'is-active', '--quiet', 'ssh.socket'], 10)
    except (subprocess.TimeoutExpired, OSError) as error:
        raise PreparationError(14, 'Could not check whether OpenSSH is active.') from error


def main():
    if len(sys.argv) != 1 or sys.platform != 'linux' or os.geteuid() != 0:
        raise SystemExit('This fixed action needs administrator approval on the Linux PC.')
    os.chdir('/')
    os.environ.clear()
    os.environ.update(PATH='/usr/sbin:/usr/bin:/sbin:/bin', LANG='C', DEBIAN_FRONTEND='noninteractive')
    try:
        prepare()
    except PreparationError as error:
        print(error, file=sys.stderr)
        raise SystemExit(error.code) from None


if __name__ == '__main__':
    main()
