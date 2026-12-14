ENV["VAGRANT_NO_PARALLEL"] = "1"
require "yaml"
settings = YAML.load_file(File.join(__dir__, "infra.yml"))
Vagrant.configure("2") do |config|
  config.vm.box = settings.fetch("box")
  config.ssh.insert_key = true
  config.vm.define "debian1" do |vm|
    c = settings.fetch("controller")
    vm.vm.hostname = c.fetch("hostname")
    vm.vm.synced_folder ".", "/vagrant", type: "virtiofs"
    vm.vm.provider :libvirt do |libvirt|
      libvirt.memorybacking :source, type: "memfd"
      libvirt.memorybacking :access, mode: "shared"
      libvirt.memory = c.fetch("memory")
      libvirt.cpus = c.fetch("cpus")
    end
    vm.vm.provision "shell", path: "provisioning/controller.sh"
  end
  config.vm.define "gitlab" do |vm|
    g = settings.fetch("gitlab")
    vm.vm.hostname = g.fetch("hostname")
    vm.vm.synced_folder ".", "/vagrant", disabled: true
    vm.vm.provider :libvirt do |libvirt|
      libvirt.memory = g.fetch("memory")
      libvirt.cpus = g.fetch("cpus")
      libvirt.machine_virtual_size = g.fetch("disk")
    end
    vm.vm.provision "ansible", run: "always" do |ansible|
      ansible.compatibility_mode = "2.0"
      ansible.playbook = "provisioning/bootstrap.yml"
      ansible.limit = "gitlab"
    end
  end
end
