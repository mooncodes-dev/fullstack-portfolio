import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "스트리트 패션 디자이너 포트폴리오",
  description: "패션 디자인 작업물과 룩북을 소개하고, 컬렉션 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 컬렉션을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
