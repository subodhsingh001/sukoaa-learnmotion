import Manager from '../../manager';
export default async function Edit({params}:{params:Promise<{kind:string;record:string}>}){const {kind,record}=await params;return <Manager kind={kind} record={record}/>}
