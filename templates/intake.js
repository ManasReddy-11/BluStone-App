const drop = document.querySelector('#drop');
if (drop) {
  const input = document.querySelector('#files');
  const count = document.querySelector('#chosen');
  function update(){
    const files = Array.from(input.files);
    const total = files.reduce((n,file)=>n+file.size,0);
    const problem = files.length>5 || total>=3000000 ? 'Choose at most 5 files under 3 MB combined.' : '';
    input.setCustomValidity(problem);
    count.textContent = problem || files.map(f=>f.name).join(' · ') || 'Select exports';
  }
  input.addEventListener('change', update);
  drop.addEventListener('dragover', e=>{e.preventDefault();drop.classList.add('hover')});
  drop.addEventListener('dragleave', ()=>drop.classList.remove('hover'));
  drop.addEventListener('drop', e=>{
    e.preventDefault();
    drop.classList.remove('hover');
    input.files = e.dataTransfer.files;
    update();
  });
}
const code = document.querySelector('#invite-code');
if(code && location.hash) {
  code.value = location.hash.slice(1);
  history.replaceState(null, '', location.pathname);
}