import Manager from '../manager';
export default async function Listing({params}:{params:Promise<{kind:string}>}){return <Manager kind={(await params).kind}/>}
