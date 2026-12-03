import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "전자레인지 간편 요리 레시피 사이트",
  description: "전자레인지 간편 요리 레시피를 공유하고, 요리 이름으로 레시피를 검색할 수 있다. 회원가입과 로그인으로 나만의 레시피를 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
