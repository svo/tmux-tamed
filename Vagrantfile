ENV['VAGRANT_DEFAULT_PROVIDER'] = 'docker'

VAGRANTFILE_API_VERSION = '2'.freeze
PLAYBOOK = 'infrastructure/ansible/playbook-development.yml'.freeze

Vagrant.configure(VAGRANTFILE_API_VERSION) do |config|
  config.ssh.extra_args = ["-t", "cd /vagrant; bash --login"]
  config.vm.define 'development' do |development|
    development.vm.provision 'shell', privileged: true, run: 'always', inline: <<-SHELL
      chgrp vagrant /var/run/docker.sock
    SHELL

    development.vm.provider :docker do |docker|
      docker.image = "svanosselaer/tmux-tamed-development:latest"
      docker.has_ssh = true
      docker.pull = true
      docker.volumes = [
        '/var/run/docker.sock:/var/run/docker.sock'
      ]
    end

    if Vagrant.has_plugin?("vagrant-cachier")
      development.cache.scope = :machine
      development.cache.enable :apt
    end

    development.vm.hostname = 'tmux-tamed-vagrant'
    development.vm.network :forwarded_port, id: 'ssh', guest: 22, host: 2320, host_ip: '127.0.0.1'

    development.vm.provision :ansible do |ansible|
      ansible.playbook = PLAYBOOK
      ansible.compatibility_mode = '2.0'
      ansible.extra_vars = {
        ansible_python_interpreter: '/usr/bin/python3'
      }
    end
  end
end
