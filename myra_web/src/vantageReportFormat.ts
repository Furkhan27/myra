export type ReportBlock={kind:'heading'|'bullet'|'paragraph';text:string};
export function reportBlocks(input:string):ReportBlock[]{
  return input.replace(/\r\n?/g,'\n').split('\n').flatMap((line):ReportBlock[]=>{
    const s=line.trim();
    if(!s||/^[-*_]{3,}$/.test(s))return [];
    const heading=s.match(/^#{1,6}\s+(.+)$/)||s.match(/^\*\*((?:\d+[.)]\s+)?[^*]+)\*\*$/);
    if(heading)return [{kind:'heading',text:heading[1].replace(/^\d+[.)]\s+/,'')}];
    const bullet=s.match(/^(?:[-*•]\s+|\d+[.)]\s+)(.+)$/);
    if(bullet)return [{kind:'bullet',text:bullet[1]}];
    return [{kind:'paragraph',text:s}];
  });
}
export function reportSections(input:string){
  const sections:{title:string;blocks:ReportBlock[]}[]=[];
  let current={title:'Research summary',blocks:[] as ReportBlock[]};
  for(const block of reportBlocks(input)){
    if(block.kind==='heading'){
      if(current.blocks.length)sections.push(current);
      current={title:block.text,blocks:[]};
    }else current.blocks.push(block);
  }
  if(current.blocks.length)sections.push(current);
  return sections;
}
export function countChecks(checks:{passed?:boolean|null}[]){
  return {passed:checks.filter(c=>c.passed===true).length,failed:checks.filter(c=>c.passed===false).length,unknown:checks.filter(c=>c.passed!==true&&c.passed!==false).length};
}
