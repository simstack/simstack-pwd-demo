Place your selected UPF files here for QE batch calculations. Set each EVMaterial's
pseudopotential to its filename and EVSettings.pseudo_directory to
`/local/pseudopotentials` inside Docker. Only Al's upstream pseudopotential is
provided by the upstream PWD checkout. Additional files are user-supplied and
must match the element and calculation profile. Their redistribution terms and
convergence need separate consideration. UPF files in this directory are ignored
by Git and the Docker build context; Runner reads them through the local mount.
